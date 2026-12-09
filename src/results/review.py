"""Staff review of uploads: the queue, and what a reviewer stores."""

import logging
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from results import confirmation, machine_checks, notifications
from results.models import (
    ApprovedAgent,
    Notification,
    Review,
    ReviewerGrant,
    ReviewItem,
    Strike,
)
from results.qr import FORM_SERIES
from results.races import RACES, candidates_for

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
    """A KuraZetu reviewer: an approved grant naming no party."""
    grant = grant_of(account)
    return (
        grant is not None
        and grant.status == ReviewerGrant.APPROVED
        and grant.party_id is None
        # An approved agent cannot also review.
        and not ApprovedAgent.objects.filter(
            account=account, revoked_at__isnull=True
        ).exists()
    )


def is_party_reviewer(account):
    """A party reviewer: an approved grant naming a party. Never a support."""
    grant = grant_of(account)
    return (
        grant is not None
        and grant.status == ReviewerGrant.APPROVED
        and grant.party_id is not None
        and not ApprovedAgent.objects.filter(
            account=account, revoked_at__isnull=True
        ).exists()
    )


def party_items(account):
    """The items behind alerts sent to party representatives, which a party
    reviewer may choose among, newest first."""
    alerted = Notification.objects.filter(
        audience=Notification.REPRESENTATIVES, polling_station__isnull=False
    ).values("polling_station")
    return (
        ReviewItem.objects.filter(
            upload__polling_station__in=alerted, upload__is_current=True
        )
        .exclude(reviews__reviewer=account)
        .select_related("upload__polling_station__polling_center")
        .order_by("-created_at")[:100]
    )


def take(account, item_id):
    """A party reviewer holds a chosen item, unless someone else holds it."""
    now = timezone.now()
    with transaction.atomic():
        item = (
            ReviewItem.objects.select_for_update()
            .filter(pk__in=[i.pk for i in party_items(account)], pk=item_id)
            .filter(
                Q(held_until__isnull=True) | Q(held_until__lte=now) | Q(held_by=account)
            )
            .first()
        )
        if item is None:
            raise ReviewRefused("not_available", "Someone else is reviewing this item.")
        item.held_by = account
        item.held_until = now + HOLD
        item.save(update_fields=["held_by", "held_until"])
    return item


def add_item(upload, reason):
    """Queue an upload for review, once for each reason."""
    priority = reason in ReviewItem.PRIORITY
    item, created = ReviewItem.objects.get_or_create(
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


def held(reviewer):
    return ReviewItem.objects.filter(
        held_by=reviewer, held_until__gt=timezone.now(), closed_at__isnull=True
    ).first()


def still_open(item):
    """Close an item whose upload was replaced or stopped counting. A
    changed form or a contradicted entry does not count and is still
    reviewed."""
    upload = item.upload
    if upload.is_current and (
        upload.countable
        or item.reason in (ReviewItem.CHANGED_FORM, ReviewItem.CONTRADICTED)
    ):
        return True
    item.closed_at = timezone.now()
    item.held_by = None
    item.save(update_fields=["closed_at", "held_by"])
    return False


def next_item(reviewer):
    """The item the reviewer holds, or the next one the system gives them.

    A reviewer never gets an upload they made, one in their own ward, or
    one they already reviewed or skipped.
    """
    holding = held(reviewer)
    if holding is not None:
        return holding
    return _give(reviewer, closed=False) or _give(reviewer, closed=True)


def _give(reviewer, closed):
    """Hold the first item in the queue for the reviewer. Items that already
    have the readings they need are given only when no open item is left,
    and each reviewer reads an item once."""
    now = timezone.now()
    with transaction.atomic():
        queue = (
            ReviewItem.objects.filter(closed_at__isnull=not closed)
            .filter(Q(held_until__isnull=True) | Q(held_until__lte=now))
            .exclude(upload__added_by=reviewer)
            .exclude(reviews__reviewer=reviewer)
            .select_related("upload")
            .order_by("-priority", "created_at", "pk")
        )
        if reviewer.polling_center_id is not None:
            queue = queue.exclude(
                upload__polling_station__polling_center__ward_id=(
                    reviewer.polling_center.ward_id
                )
            )
        if closed:
            queue = queue.filter(upload__is_current=True)
        for item in queue.select_for_update(skip_locked=True, of=("self",)):
            if not closed and not still_open(item):
                continue
            item.held_by = reviewer
            item.held_until = now + HOLD
            item.save(update_fields=["held_by", "held_until"])
            log.info(
                "review item opened",
                extra={"item": item.pk, "reviewer": reviewer.pk},
            )
            return item
    return None


def item_for(reviewer, item_id):
    """An item the reviewer holds now, or ReviewRefused."""
    item = (
        ReviewItem.objects.select_related(
            "upload__polling_station__polling_center__ward__constituency__county"
        )
        .filter(pk=item_id, held_by=reviewer, held_until__gt=timezone.now())
        .first()
    )
    # An item that has its readings may still be read (by a reviewer given
    # it after the queue emptied, or by a party reviewer); a replaced one not.
    if item is None or not item.upload.is_current:
        raise ReviewRefused(
            "not_held", "This item is no longer yours. Open the next one."
        )
    return item


def ballot(item):
    upload = item.upload
    return machine_checks._ballot(upload.polling_station, RACES[upload.race])


def form_number(item):
    return f"{FORM_SERIES[item.upload.race]}A"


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
    if (
        upload.contradicted
        and review.party_id is None
        and review.votes == upload.votes
        and rejected == upload.rejected_votes
        and disputed == upload.disputed_votes
    ):
        # The reviewer read what the uploader typed: it counts again.
        upload.contradicted = False
        upload.save(update_fields=["contradicted"])
        Strike.objects.filter(upload=upload, removed_at__isnull=True).update(
            removed_at=timezone.now(), removed_by=reviewer
        )
    confirmation.refresh(upload.polling_station, upload.race)
    return review


def mark_unreadable(reviewer, item, part):
    """The reviewer cannot read the photo. No support; the uploader is
    told to retake."""
    if part not in UNREADABLE_PARTS:
        raise ReviewRefused("invalid_part", "Say which part cannot be read.")
    return _store(reviewer, item, kind=Review.UNREADABLE, unreadable_part=part)


def skip(reviewer, item):
    """Back to the queue; never offered to this reviewer again."""
    return _store(reviewer, item, kind=Review.SKIPPED)


def answer_differences(reviewer, review, answers):
    if review.reviewer_id != reviewer.pk or review.kind != Review.READING:
        raise ReviewRefused("not_yours", "This review is not yours.")
    if review.item.reason != ReviewItem.CHANGED_FORM:
        raise ReviewRefused("no_differences", "This item has no differences.")
    if not answers or set(answers.values()) - DIFFERENCE_ANSWERS:
        raise ReviewRefused("invalid_answer", "Answer each difference.")
    review.differences = {**review.differences, **answers}
    review.save(update_fields=["differences"])
    upload = review.item.upload
    answered = set(review.differences.values())
    if "seen" in answered:
        level = Notification.CONFIRMED
    elif answered == {"not_seen"}:
        level = Notification.WITHDRAWN
    else:
        return review
    notifications.on_flag(
        upload.polling_station, upload.race, Notification.FORM_CHANGED, level
    )
    return review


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
        if not number and answer not in CHECKLIST[question]:
            raise ReviewRefused("checklist", "Answer every question on the checklist.")


def _store(reviewer, item, **fields):
    grant = grant_of(reviewer)
    with transaction.atomic():
        review = Review.objects.create(
            item=item,
            reviewer=reviewer,
            party=grant.party if grant else None,
            **fields,
        )
        item.held_by = None
        item.held_until = None
        readings = item.reviews.filter(kind=Review.READING, party__isnull=True).values(
            "reviewer"
        )
        if fields["kind"] == Review.UNREADABLE or (
            readings.distinct().count() >= item.readings_needed
        ):
            item.closed_at = item.closed_at or timezone.now()
        item.save(update_fields=["held_by", "held_until", "closed_at"])
    log.info(
        "review stored",
        extra={"item": item.pk, "reviewer": reviewer.pk, "kind": review.kind},
    )
    return review
