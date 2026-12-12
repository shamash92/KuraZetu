"""The reviewer dashboard's API. A reviewer sees one assigned photo and an
empty form, and earlier reviews only after storing their own."""

import logging

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Avg, Count, F, Q
from django.db.models.functions import JSONObject
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import WEB_AND_NATIVE_AUTHENTICATION
from accounts.models import mask_phone_number
from results import reading, review
from results.api.agreement_views import _without_metadata
from results.models import (
    ApprovedAgent,
    MachineCheck,
    Review,
    ReviewerGrant,
    ReviewItem,
)
from results.races import RACES

log = logging.getLogger("results.review")

SOURCE_KURAZETU = "KuraZetu reviewer"
SOURCE_PARTY = "Party reviewer"


def _refused(error):
    return Response(
        {"code": error.code, "error": error.message},
        status=status.HTTP_400_BAD_REQUEST,
    )


class ReviewerView(APIView):
    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        log.info(
            "review page",
            extra={"account": request.user.pk, "path": request.path},
        )


class VolunteerView(ReviewerView):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not review.is_reviewer(request.user):
            raise PermissionDenied("Reviewer access is required.")


class HomeView(ReviewerView):
    """The grant's status, the queue counts, and any item being held."""

    def get(self, request):
        grant = review.grant_of(request.user)
        body = {
            "grant": grant.status if grant else None,
            "party": grant.party.name if grant and grant.party else None,
            "reviewer": grant.pk if grant else None,
            "may_review": review.is_reviewer(request.user),
            "staff": request.user.is_staff,
        }
        if body["may_review"]:
            holding = review.held(request.user)
            body["comparison"] = review.pending_comparison(request.user)
            body["counts"] = review.counts()
            if (
                not holding
                and not body["comparison"]
                and not any(body["counts"].values())
            ):
                body["additional"] = review.has_additional_work(request.user)
            body["holding"] = (
                {"id": holding.pk, "held_until": holding.held_until}
                if holding
                else None
            )
        return Response(body)


class ApplyView(ReviewerView):
    def post(self, request):
        if not request.user.is_phone_verified:
            return Response(
                {"code": "not_allowed", "error": "Verify your phone number first."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if ApprovedAgent.objects.filter(
            account=request.user, revoked_at__isnull=True
        ).exists():
            return Response(
                {
                    "code": "not_allowed",
                    "error": "A party agent cannot also be a reviewer.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        grant, _ = ReviewerGrant.objects.get_or_create(account=request.user)
        return Response({"grant": grant.status}, status=status.HTTP_201_CREATED)


def _item_body(request, item):
    upload = item.upload
    return {
        "id": item.pk,
        "reviewer": review.grant_of(request.user).pk,
        "form": review.form_number(item),
        "race": RACES[upload.race].key,
        "held_until": item.held_until,
        "photo": request.build_absolute_uri(
            reverse("review-item-photo", args=[item.pk])
        ),
        "candidates": [
            {"id": c["aspirant_id"], "name": c["name"], "party": c["party"]}
            for c in review.ballot(item)
        ],
        "checklist": list(review.CHECKLIST),
    }


class NextView(VolunteerView):
    def post(self, request):
        try:
            item = review.next_item(request.user)
        except review.ReviewRefused as error:
            return _refused(error)
        if item is None:
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response(_item_body(request, item))


class QueueView(ReviewerView):
    """Staff only. Keep reasons and station names out of blind review."""

    def get(self, request):
        if not request.user.is_staff:
            return Response(status=status.HTTP_403_FORBIDDEN)
        now = timezone.now()
        items = (
            ReviewItem.objects.filter(closed_at__isnull=True)
            .select_related(
                "upload__polling_station__polling_center__ward__constituency__county"
            )
            .annotate(
                readings=Count(
                    "reviews__reviewer",
                    filter=Q(reviews__kind=Review.READING, reviews__party__isnull=True),
                    distinct=True,
                )
            )
            .order_by("-priority", "created_at", "pk")
        )
        page = Paginator(items, 100).get_page(request.query_params.get("page", 1))
        available = review.comparisons_for(
            item.upload for item in page if item.reason == ReviewItem.CHANGED_FORM
        )
        reasons = dict(ReviewItem.REASONS)
        return Response(
            {
                "page": page.number,
                "total": page.paginator.count,
                "items": [
                    {
                        "id": item.pk,
                        "reason": (
                            "Changed form — restore missing comparison"
                            if item.reason == ReviewItem.CHANGED_FORM
                            and item.upload_id not in available
                            else reasons[item.reason]
                        ),
                        "priority": item.priority,
                        "waiting_since": item.created_at,
                        "readings": item.readings,
                        "readings_needed": item.readings_needed,
                        "station": item.upload.polling_station.polling_center.name,
                        "stream": item.upload.polling_station.stream_number,
                        "county": (
                            item.upload.polling_station.polling_center.ward.constituency.county.name
                        ),
                        "race": item.upload.race,
                        "held": (
                            None
                            if item.held_until is None or item.held_until <= now
                            else (
                                "you" if item.held_by_id == request.user.pk else "other"
                            )
                        ),
                    }
                    for item in page
                ],
            }
        )


class ItemView(VolunteerView):
    def get(self, request, item_id):
        try:
            item = review.item_for(request.user, item_id)
        except review.ReviewRefused as error:
            return _refused(error)
        return Response(_item_body(request, item))


class ItemPhotoView(VolunteerView):
    """Only to the reviewer holding the item, or one who has reviewed it."""

    def get(self, request, item_id):
        item = get_object_or_404(ReviewItem, pk=item_id)
        holding = review.held(request.user)
        compared = (
            item.reason == ReviewItem.CHANGED_FORM
            and item.reviews.filter(reviewer=request.user, kind=Review.READING).exists()
        )
        if holding != item and not compared:
            return Response(status=status.HTTP_404_NOT_FOUND)
        response = HttpResponse(
            _without_metadata(item.upload), content_type="image/jpeg"
        )
        response["Cache-Control"] = "private, no-store"
        response["Content-Disposition"] = "inline"
        return response


class EarlierPhotoView(VolunteerView):
    """The earlier photo a changed form was compared with. Only to a
    reviewer who has stored their own review of the item."""

    def get(self, request, item_id):
        item = get_object_or_404(
            ReviewItem.objects.select_related("upload__disputes"), pk=item_id
        )
        reviewed = item.reviews.filter(
            reviewer=request.user, kind=Review.READING
        ).exists()
        if (
            item.reason != ReviewItem.CHANGED_FORM
            or not reviewed
            or item.upload.disputes is None
        ):
            return Response(status=status.HTTP_404_NOT_FOUND)
        response = HttpResponse(
            _without_metadata(item.upload.disputes), content_type="image/jpeg"
        )
        response["Cache-Control"] = "private, no-store"
        response["Content-Disposition"] = "inline"
        return response


class AssignmentSerializer(serializers.Serializer):
    held_until = serializers.DateTimeField()

    def assignment(self, request, item_id):
        item = review.item_for(request.user, item_id)
        if item.held_until != self.validated_data["held_until"]:
            raise review.ReviewRefused(
                "expired", "This reservation expired. Open the current assignment."
            )
        return item


class ReadingSerializer(AssignmentSerializer):
    votes = serializers.DictField(child=serializers.IntegerField(min_value=0))
    rejected_votes = serializers.IntegerField(min_value=0)
    disputed_votes = serializers.IntegerField(min_value=0)
    checklist = serializers.DictField()


class ReadingView(VolunteerView):
    def post(self, request, item_id):
        data = ReadingSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            item = data.assignment(request, item_id)
            stored = review.store_reading(
                request.user,
                item,
                data.validated_data["votes"],
                data.validated_data["rejected_votes"],
                data.validated_data["disputed_votes"],
                data.validated_data["checklist"],
            )
        except review.ReviewRefused as error:
            return _refused(error)
        return Response({"review": stored.pk}, status=status.HTTP_201_CREATED)


class SkipView(VolunteerView):
    """Skip: the photo cannot be read (with the part), or another reason."""

    def post(self, request, item_id):
        data = AssignmentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            item = data.assignment(request, item_id)
            if request.data.get("reason") == "unreadable":
                stored = review.mark_unreadable(
                    request.user, item, request.data.get("part")
                )
            else:
                stored = review.skip(request.user, item)
        except review.ReviewRefused as error:
            return _refused(error)
        return Response({"review": stored.pk}, status=status.HTTP_201_CREATED)


def _tally(review_row):
    return {
        "votes": review_row.votes,
        "rejected": review_row.rejected_votes,
        "disputed": review_row.disputed_votes,
    }


def _source(review_row):
    return SOURCE_PARTY if review_row.party_id else SOURCE_KURAZETU


def _machine_tally(upload):
    """The machine reading of the upload's photo as a tally, or None when
    it was not read in full."""
    check = (
        MachineCheck.objects.filter(
            upload=upload, kind=MachineCheck.READ, status=MachineCheck.DONE
        )
        .exclude(reply__isnull=True)
        .first()
    )
    if check is None:
        return None
    ids = {c["ballot_number"]: c["aspirant_id"] for c in check.input["candidates"]}
    try:
        filled = reading.prefill(check.reply, list(ids))
    except (KeyError, TypeError):
        return None
    if None in filled["votes"].values() or None in (
        filled["rejected"],
        filled["disputed"],
    ):
        return None
    return {
        "votes": {str(ids[n]): v for n, v in filled["votes"].items()},
        "rejected": filled["rejected"],
        "disputed": filled["disputed"],
    }


class HistoryView(VolunteerView):
    """Opens only after the reviewer's own review is stored. Names no one."""

    def get(self, request, item_id):
        item = get_object_or_404(
            ReviewItem.objects.select_related("upload"), pk=item_id
        )
        own = (
            item.reviews.filter(reviewer=request.user)
            .exclude(kind=Review.SKIPPED)
            .first()
        )
        if own is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        upload = item.upload
        others = (
            item.reviews.exclude(pk=own.pk)
            .exclude(kind=Review.SKIPPED)
            .select_related("party")
            .order_by("created_at")
        )
        body = {
            "id": item.pk,
            "reason": item.get_reason_display(),
            "candidates": [
                {"id": c["aspirant_id"], "name": c["name"]} for c in review.ballot(item)
            ],
            "own": self.entry(own),
            "earlier": [self.entry(r) for r in others],
            "photo": request.build_absolute_uri(
                reverse("review-item-photo", args=[item.pk])
            ),
        }
        if own.kind == Review.READING:
            mine = _tally(own)
            body["equals_uploader"] = mine == {
                "votes": upload.votes,
                "rejected": upload.rejected_votes,
                "disputed": upload.disputed_votes,
            }
            machine = _machine_tally(upload)
            body["equals_machine"] = None if machine is None else mine == machine
            if item.reason == ReviewItem.ARITHMETIC:
                body["sum"] = sum(own.votes.values())
                body["written_total"] = own.checklist.get("valid_total")
            if item.reason == ReviewItem.CHANGED_FORM:
                body["changed_form"] = self.changed_form(request, upload, own)
        return Response(body)

    def entry(self, row):
        return {
            "id": row.pk,
            "at": row.created_at,
            "source": _source(row),
            "party": row.party.name if row.party_id else None,
            "kind": row.kind,
            "unreadable_part": row.unreadable_part,
            **(_tally(row) if row.kind == Review.READING else {}),
            "checklist": row.checklist,
        }

    def changed_form(self, request, upload, own):
        """Both photos and each difference the model reported."""
        comparison = review.comparison_for(upload)
        if not comparison or upload.disputes_id is None:
            return None
        return {
            "choice": own.photo_choice,
            "closed": own.item.closed_at is not None,
            "earlier_photo": request.build_absolute_uri(
                reverse("review-item-earlier-photo", args=[own.item_id])
            ),
            "differences": [
                {
                    "id": str(index),
                    "part": difference.get("part"),
                    "kind": difference.get("kind"),
                    "answer": own.differences.get(str(index)),
                }
                for index, difference in enumerate(comparison.reply["differences"])
            ],
        }


class DifferencesView(VolunteerView):
    def post(self, request, item_id):
        own = get_object_or_404(
            Review, item_id=item_id, reviewer=request.user, kind=Review.READING
        )
        try:
            review.answer_differences(
                request.user,
                own,
                request.data.get("answers"),
                request.data.get("choice"),
            )
        except review.ReviewRefused as error:
            return _refused(error)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MineView(VolunteerView):
    """The reviewer's own past reviews, newest first. Names no station for a
    KuraZetu reviewer."""

    def get(self, request):
        rows = (
            Review.objects.filter(reviewer=request.user)
            .exclude(kind=Review.SKIPPED)
            .select_related("item__upload__polling_station__polling_center")
            .order_by("-created_at")[:200]
        )
        return Response(
            [
                {
                    "item": row.item_id,
                    "at": row.created_at,
                    "outcome": "stored" if row.kind == Review.READING else "unreadable",
                    "station": None,
                }
                for row in rows
            ]
        )


class StatsView(ReviewerView):
    """Queue figures for staff and reviewers. Reasons and unresolved
    comparisons are staff only, so a reviewer cannot tell why a photo was sent."""

    def get(self, request):
        staff = request.user.is_staff
        if not staff and not review.is_reviewer(request.user):
            return Response(status=status.HTTP_403_FORBIDDEN)
        now = timezone.now()
        waiting = ReviewItem.objects.filter(closed_at__isnull=True)
        closed = ReviewItem.objects.filter(closed_at__isnull=False).annotate(
            waited=F("closed_at") - F("created_at")
        )
        average = closed.aggregate(average=Avg("waited"))["average"]
        repeated = (
            Review.objects.filter(kind=Review.READING)
            .values("item_id")
            .annotate(
                readings=Count("pk"),
                variants=Count(
                    JSONObject(
                        votes="votes",
                        rejected="rejected_votes",
                        disputed="disputed_votes",
                    ),
                    distinct=True,
                ),
            )
            .filter(readings__gte=2)
        )
        body = {
            **review.counts(),
            "reviewers_active": ReviewItem.objects.filter(held_until__gt=now)
            .values("held_by")
            .distinct()
            .count(),
            "average_wait_minutes": (
                round(average.total_seconds() / 60) if average else None
            ),
            "read_twice": repeated.count(),
            "readings_differ": repeated.filter(variants__gt=1).count(),
            "mine": Review.objects.filter(
                reviewer=request.user, kind=Review.READING
            ).count(),
        }
        if staff:
            body["unresolved"] = (
                waiting.filter(reason=ReviewItem.CHANGED_FORM)
                .annotate(choices=Count("reviews", filter=~Q(reviews__photo_choice="")))
                .filter(choices__gte=2)
                .count()
            )
            body["waiting"] = dict(
                waiting.values_list("reason").annotate(n=Count("pk")).order_by()
            )
        return Response(body)


class ApplicationsView(ReviewerView):
    """Open reviewer applications, for staff to approve or decline."""

    def get(self, request):
        if not request.user.is_staff:
            return Response(status=status.HTTP_403_FORBIDDEN)
        grants = (
            ReviewerGrant.objects.filter(
                status=ReviewerGrant.APPLIED,
                account__active=True,
                account__is_phone_verified=True,
            )
            .select_related("account__polling_center__ward__constituency__county")
            .order_by("applied_at", "pk")
        )
        return Response(
            {
                "applications": [
                    {
                        "id": grant.pk,
                        "phone": mask_phone_number(grant.account.phone_number),
                        "ward": (
                            grant.account.polling_center.ward.name
                            if grant.account.polling_center
                            else None
                        ),
                        "county": (
                            grant.account.polling_center.ward.constituency.county.name
                            if grant.account.polling_center
                            else None
                        ),
                        "applied_at": grant.applied_at,
                    }
                    for grant in grants
                ]
            }
        )


class DecisionSerializer(serializers.Serializer):
    ids = serializers.ListField(
        child=serializers.IntegerField(), min_length=1, max_length=100
    )
    decision = serializers.ChoiceField(
        choices=[ReviewerGrant.APPROVED, ReviewerGrant.DECLINED]
    )


class DecideView(ReviewerView):
    """Approve or decline up to 100 open applications at once. An account
    without a verified phone is never approved."""

    def post(self, request):
        if not request.user.is_staff:
            return Response(status=status.HTTP_403_FORBIDDEN)
        body = DecisionSerializer(data=request.data)
        if not body.is_valid():
            return Response(
                {"code": "invalid_decision", "error": "Choose applications to decide."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        decision = body.validated_data["decision"]
        open_grants = ReviewerGrant.objects.filter(
            pk__in=body.validated_data["ids"], status=ReviewerGrant.APPLIED
        )
        if decision == ReviewerGrant.APPROVED:
            open_grants = open_grants.filter(
                account__active=True, account__is_phone_verified=True
            ).exclude(
                account__in=ApprovedAgent.objects.filter(
                    revoked_at__isnull=True
                ).values("account")
            )
        with transaction.atomic():
            decided = list(open_grants.select_for_update().values_list("pk", flat=True))
            ReviewerGrant.objects.filter(pk__in=decided).update(
                status=decision, decided_at=timezone.now(), decided_by=request.user
            )
        log.info(
            "reviewer grants decided",
            extra={"grants": decided, "decision": decision},
        )
        return Response({"decided": decided})
