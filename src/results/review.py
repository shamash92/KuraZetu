"""Staff review of uploads: the queue, and what a reviewer stores."""

import logging
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, F, Q
from django.utils import timezone

from results import comparing, confirmation, machine_checks, notifications
from results.location import COUNTABLE
from results.models import (
    ApprovedAgent,
    MachineCheck,
    Notification,
    ResultUpload,
    Review,
    ReviewerGrant,
    ReviewItem,
    Strike,
)
from results.qr import COUNTS as QR_COUNTS
from results.qr import FORM_SERIES
from results.races import RACES, candidates_for
from stations.models import PollingStation

log = logging.getLogger("results.review")

# An item not finished in this time goes back to the queue.
HOLD = timedelta(minutes=15)

# Each checklist question and the answers it takes. A number is also a
# valid answer for the written total of valid votes.
CHECKLIST = {
    "valid_total": {"blank", "unreadable"},
    "registered_voters": {"filled", "blank", "unreadable"},
    "blank_count": {"yes", "no"},
    "figure_changed": {"yes", "no", "cannot_tell"},
    "presiding_signature": {"present", "absent", "cannot_tell"},
    "deputy_signature": {"present", "absent", "cannot_tell"},
    "stamp": {"present", "absent", "cannot_tell"},
    "agent_signatures": {"at_least_one", "none", "cannot_tell"},
}
UNREADABLE_PARTS = {"figures", "totals", "whole"}
DIFFERENCE_ANSWERS = {"seen", "not_seen", "cannot_tell"}

# Machine reading outcomes that send an upload to a reviewer.
OUTCOME_REASONS = {
    "alteration_reported": ReviewItem.CHANGED_FIGURE,
    "photo_of_screen": ReviewItem.SCREEN_PHOTO,
    "content_flagged": ReviewItem.CHANGED_FIGURE,
}


class ReviewRefused(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def grant_of(account):
    return ReviewerGrant.objects.filter(account=account).first()


def is_reviewer(account):
    """A KuraZetu reviewer: a phone-verified account with an approved grant
    naming no party."""
    grant = grant_of(account)
    return (
        account.is_active
        and account.is_phone_verified
        and account.polling_center_id is not None
        and account.role != "party_agent"
        and grant is not None
        and grant.status == ReviewerGrant.APPROVED
        and grant.party_id is None
        # An approved agent cannot also review.
        and not ApprovedAgent.objects.filter(
            account=account, revoked_at__isnull=True
        ).exists()
    )


def add_item(upload, reason):
    """Queue an upload for review, once for each reason."""
    priority = reason in ReviewItem.PRIORITY
    item, _ = ReviewItem.objects.get_or_create(
        upload=upload,
        reason=reason,
        defaults={"priority": priority, "readings_needed": 2 if priority else 1},
    )
    return item


def counts():
    """The open items, split into priority and other."""
    waiting = ReviewItem.objects.filter(closed_at__isnull=True)
    return {
        "priority": waiting.filter(priority=True).count(),
        "other": waiting.filter(priority=False).count(),
    }


def eligible_items(reviewer):
    """Exclude prior exposure, including other reasons for the same photo."""
    seen = Review.objects.filter(reviewer=reviewer)
    return (
        ReviewItem.objects.filter(
            upload__is_current=True,
            upload__review_excluded=False,
        )
        .filter(
            Q(reason=ReviewItem.CHANGED_FORM)
            | Q(
                upload__location_grade__in=COUNTABLE,
                upload__server_qr_result__in=QR_COUNTS,
            )
        )
        .exclude(upload__added_by=reviewer)
        .exclude(upload__disputes__added_by=reviewer)
        .exclude(
            upload__polling_station__polling_center__ward_id=reviewer.polling_center.ward_id
        )
        .exclude(upload_id__in=seen.values("item__upload_id"))
        .exclude(upload__disputes_id__in=seen.values("item__upload_id"))
        .exclude(
            upload_id__in=seen.filter(
                item__reason=ReviewItem.CHANGED_FORM,
                item__upload__disputes__isnull=False,
            ).values("item__upload__disputes_id")
        )
    )


def additional_items(queue):
    """Only completed readings qualify. Retired items and decisions stay closed."""
    completed = (
        Review.objects.filter(
            kind=Review.READING, party__isnull=True, item__closed_at__isnull=False
        )
        .values("item_id", "item__readings_needed")
        .annotate(readers=Count("reviewer", distinct=True))
        .filter(readers__gte=F("item__readings_needed"))
    )
    waiting = ReviewItem.objects.filter(closed_at__isnull=True)
    return (
        queue.filter(
            closed_at__isnull=False,
            upload__form_changed=False,
            pk__in=completed.values("item_id"),
        )
        .exclude(reason=ReviewItem.CHANGED_FORM)
        .exclude(upload_id__in=waiting.values("upload_id"))
        .exclude(upload__disputed_by__form_changed=True)
    )


def available_items(queue, now):
    return queue.filter(Q(held_until__isnull=True) | Q(held_until__lte=now))


def has_additional_work(reviewer):
    return additional_items(
        available_items(eligible_items(reviewer), timezone.now())
    ).exists()


def current_hold(queue, reviewer, now):
    holding = queue.filter(held_by=reviewer, held_until__gt=now)
    return (
        holding.filter(closed_at__isnull=True).first()
        or additional_items(holding).first()
    )


def pending_comparison(reviewer):
    pending = (
        Review.objects.filter(
            reviewer=reviewer,
            kind=Review.READING,
            photo_choice="",
            item__reason=ReviewItem.CHANGED_FORM,
            item__closed_at__isnull=True,
            item__upload__is_current=True,
            item__upload__disputes__is_current=True,
        )
        .select_related("item__upload")
        .order_by("pk")
    )

    for row in pending:
        if comparison_for(row.item.upload):
            return row.item_id
    return None


def held(reviewer):
    if not is_reviewer(reviewer):
        return None
    return current_hold(eligible_items(reviewer), reviewer, timezone.now())


def lock_reviewer(account):
    reviewer = get_user_model().objects.select_for_update().get(pk=account.pk)
    ReviewerGrant.objects.select_for_update().filter(account=reviewer).first()
    if not is_reviewer(reviewer):
        raise ReviewRefused("not_allowed", "Reviewer access is no longer available.")
    return reviewer


@transaction.atomic
def next_item(reviewer):
    """Serialize claims by account and lock only the selected queue row."""
    reviewer = lock_reviewer(reviewer)
    if pending_comparison(reviewer):
        raise ReviewRefused("comparison_pending", "Finish comparing your photos first.")
    now = timezone.now()
    queue = eligible_items(reviewer).select_for_update(of=("self",), skip_locked=True)
    holding = current_hold(queue, reviewer, now)
    if holding:
        return holding
    ReviewItem.objects.filter(held_by=reviewer).update(held_by=None, held_until=None)
    available = available_items(queue, now)
    item = (
        available.filter(closed_at__isnull=True)
        .order_by("-priority", "-upload__form_changed", "created_at", "pk")
        .first()
    )
    if item is None:
        item = additional_items(available).order_by("closed_at", "pk").first()
    if item:
        item.held_by = reviewer
        item.held_until = now + HOLD
        item.save(update_fields=["held_by", "held_until"])
    return item


def item_for(reviewer, item_id):
    item = held(reviewer)
    if item is None or item.pk != item_id:
        raise ReviewRefused("not_held", "This assignment ended. Open the next one.")
    return item


def ballot(item):
    upload = item.upload
    return machine_checks._ballot(upload.polling_station, RACES[upload.race])


def form_number(item):
    return f"{FORM_SERIES[item.upload.race]}A"


@transaction.atomic
def store_reading(reviewer, item, votes, rejected, disputed, checklist):
    """Store a reviewer reading, which supports its tally, or raise
    ReviewRefused and store nothing."""
    upload = item.upload
    expected = {
        str(pk)
        for pk in candidates_for(
            upload.polling_station, RACES[upload.race]
        ).values_list("pk", flat=True)
    }
    if set(map(str, votes)) != expected:
        raise ReviewRefused("invalid_tally", "Type a count for every candidate.")
    for count in [*votes.values(), rejected, disputed]:
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ReviewRefused(
                "invalid_tally", "Every count must be a whole number of 0 or more."
            )
    _check_checklist(checklist)
    review = _store(
        reviewer,
        item,
        kind=Review.READING,
        votes={str(k): v for k, v in votes.items()},
        rejected_votes=rejected,
        disputed_votes=disputed,
        checklist=checklist,
    )
    if (review.votes, rejected, disputed) == (
        upload.votes,
        upload.rejected_votes,
        upload.disputed_votes,
    ):
        _release_contradicted(upload, reviewer)
    confirmation.refresh(upload.polling_station, upload.race)
    return review


def _release_contradicted(upload, reviewer):
    """A reviewer read the figures its uploader typed: a held upload counts
    again and its strike is removed."""
    released = ResultUpload.objects.filter(
        pk=upload.pk, contradicted=True, is_current=True
    ).update(contradicted=False)
    if released:
        Strike.objects.filter(upload=upload, removed_at__isnull=True).update(
            removed_at=timezone.now(), removed_by=reviewer
        )


def mark_unreadable(reviewer, item, part):
    """The reviewer cannot read the photo. No support; the uploader is
    told to retake."""
    if not isinstance(part, str) or part not in UNREADABLE_PARTS:
        raise ReviewRefused("invalid_part", "Say which part cannot be read.")
    return _store(reviewer, item, kind=Review.UNREADABLE, unreadable_part=part)


def skip(reviewer, item):
    """Back to the queue; never offered to this reviewer again."""
    return _store(reviewer, item, kind=Review.SKIPPED)


def comparisons_for(uploads):
    """Return usable comparisons keyed by the exact photo pair."""
    pairs = {
        u.pk: (u.disputes_id, u.polling_station_id, u.race)
        for u in uploads
        if u.disputes_id
    }
    if not pairs:
        return {}
    checks = (
        MachineCheck.objects.filter(
            kind=MachineCheck.COMPARE,
            read_check__upload_id__in=pairs,
            read_check__kind=MachineCheck.READ,
            read_check__status=MachineCheck.DONE,
            status=MachineCheck.DONE,
            reply__isnull=False,
        )
        .select_related("read_check")
        .order_by("pk")
    )
    schema = comparing.REPLY_FORMAT
    parts = schema["$defs"]["part"]["enum"]
    kinds = schema["properties"]["differences"]["items"]["properties"]["kind"]["enum"]
    valid = {}
    for check in checks:
        key = check.read_check.upload_id
        if pairs[key] != (check.reference_id, check.polling_station_id, check.race):
            continue
        if (check.read_check.polling_station_id, check.read_check.race) != pairs[key][
            1:
        ]:
            continue
        differences = (
            check.reply.get("differences") if isinstance(check.reply, dict) else None
        )
        if (
            isinstance(differences, list)
            and differences
            and all(
                isinstance(d, dict)
                and d.get("part") in parts
                and d.get("kind") in kinds
                for d in differences
            )
        ):
            valid[key] = check
    return valid


def comparison_for(upload):
    return comparisons_for([upload]).get(upload.pk)


@transaction.atomic
def answer_differences(reviewer, review, answers, choice):
    reviewer = lock_reviewer(reviewer)
    station = PollingStation.objects.select_for_update().get(
        pk=review.item.upload.polling_station_id
    )
    item = ReviewItem.objects.select_for_update().get(pk=review.item_id)
    upload = item.upload
    review.refresh_from_db()
    if (
        review.reviewer_id != reviewer.pk
        or review.kind != Review.READING
        or review.party_id
    ):
        raise ReviewRefused("not_yours", "This review is not yours.")
    comparison = comparison_for(upload)
    if (
        item.reason != ReviewItem.CHANGED_FORM
        or not comparison
        or not upload.disputes_id
    ):
        raise ReviewRefused("no_differences", "This item has no differences.")
    expected = {str(i) for i in range(len(comparison.reply["differences"]))}
    if (
        not isinstance(answers, dict)
        or set(answers) != expected
        or any(
            not isinstance(v, str) or v not in DIFFERENCE_ANSWERS
            for v in answers.values()
        )
        or choice not in ("first", "second", "cannot_tell")
    ):
        raise ReviewRefused(
            "invalid_answer", "Answer each difference and choose a photo."
        )
    if review.photo_choice == choice and review.differences == answers:
        return
    if (
        review.photo_choice
        or item.closed_at
        or not upload.is_current
        or not upload.disputes.is_current
    ):
        raise ReviewRefused("closed", "This comparison has ended.")
    review.differences = answers
    review.photo_choice = choice
    review.save(update_fields=["differences", "photo_choice"])
    _alert_form_changed(item, station, upload.race)
    matching = (
        item.reviews.filter(
            kind=Review.READING,
            party__isnull=True,
            reviewer__isnull=False,
            photo_choice=choice,
        )
        .values("reviewer")
        .distinct()
    )
    if choice == "cannot_tell" or matching.count() < 2:
        return
    if not upload.countable:
        item.closed_at = timezone.now()
        item.held_by = None
        item.held_until = None
        item.save(update_fields=["held_by", "held_until", "closed_at"])
        return
    loser = upload.pk if choice == "first" else upload.disputes_id
    ResultUpload.objects.filter(Q(pk=loser) | Q(agrees_with_id=loser)).update(
        review_excluded=True
    )
    ResultUpload.objects.filter(pk=upload.pk).update(resolved_photo=choice)
    ReviewItem.objects.filter(
        Q(pk=item.pk)
        | Q(
            upload__review_excluded=True,
            upload__polling_station=station,
            upload__race=upload.race,
        ),
        closed_at__isnull=True,
    ).update(closed_at=timezone.now(), held_by=None, held_until=None)
    confirmation.refresh(station, upload.race)


def _alert_form_changed(item, station, race):
    """Confirm or withdraw the form-changed alert once two KuraZetu reviewers
    agree, as a photo decision needs two."""
    seen, clear = set(), set()
    for reviewer_id, differences in item.reviews.filter(
        kind=Review.READING, party__isnull=True, reviewer__isnull=False
    ).values_list("reviewer", "differences"):
        answers = set(differences.values())
        if "seen" in answers:
            seen.add(reviewer_id)
        elif answers == {"not_seen"}:
            clear.add(reviewer_id)
    if len(seen) >= 2:
        level = Notification.CONFIRMED
    elif len(clear) >= 2:
        level = Notification.WITHDRAWN
    else:
        return
    notifications.on_flag(station, race, Notification.FORM_CHANGED, level)


def _check_checklist(checklist):
    if set(checklist) != set(CHECKLIST):
        raise ReviewRefused("checklist", "Answer every question on the checklist.")
    for question, answer in checklist.items():
        number = (
            question == "valid_total"
            and isinstance(answer, int)
            and not isinstance(answer, bool)
            and answer >= 0
        )
        if not number and (
            not isinstance(answer, str) or answer not in CHECKLIST[question]
        ):
            raise ReviewRefused("checklist", "Answer every question on the checklist.")


def _store(reviewer, item, **fields):
    with transaction.atomic():
        reviewer = lock_reviewer(reviewer)
        PollingStation.objects.select_for_update().get(
            pk=item.upload.polling_station_id
        )
        locked = ReviewItem.objects.select_for_update().get(pk=item.pk)
        if locked.held_until != item.held_until:
            raise ReviewRefused("not_held", "This assignment ended.")
        item = item_for(reviewer, locked.pk)
        review = Review.objects.create(
            item=item,
            reviewer=reviewer,
            **fields,
        )
        item.held_by = None
        item.held_until = None
        readings = item.reviews.filter(kind=Review.READING, party__isnull=True).values(
            "reviewer"
        )
        if item.reason != ReviewItem.CHANGED_FORM and (
            readings.distinct().count() >= item.readings_needed
        ):
            item.closed_at = item.closed_at or timezone.now()
        item.save(update_fields=["held_by", "held_until", "closed_at"])
    log.info(
        "review stored",
        extra={"item": item.pk, "reviewer": reviewer.pk, "kind": review.kind},
    )
    return review
