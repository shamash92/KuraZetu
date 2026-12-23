"""Results form uploads: one photo and one typed tally from one account."""

import io
import logging
import uuid

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.utils import timezone

from PIL import Image, ImageOps, UnidentifiedImageError

from results import comparing, confirmation, machine_checks, reading, review
from results.location import grade_location
from results.models import (
    MachineCheck,
    ResultState,
    ResultUpload,
    Review,
    ReviewItem,
    Strike,
    UploadDeviceFix,
)
from results.qr import MATCH, NOT_CHECKED, OTHER_STREAM, classify, read_qr
from results.races import candidates_for, race_from
from results.review_models import STRIKE_LIMIT
from stations.models import PollingStation

logger = logging.getLogger(__name__)

# Roles limited to their registered ward until upload scope is built.
WARD_LIMITED_ROLES = {"voter", "party_agent"}

# A results form cannot be read below this, and a phone photo is far above it.
MIN_SHORT_SIDE_PX = 1000
# Well above a 48-megapixel phone photo; stops an image that decodes to
# gigabytes from a small file.
MAX_PIXELS = 60_000_000
# The most voters a polling stream can have. A station registered above it
# may count up to its register.
STREAM_VOTER_LIMIT = 700
# Long side of the preview. A full photo is 6 to 10 MB and loads slowly; the
# preview is a few hundred KB.
PREVIEW_LONG_SIDE_PX = 2048


class UploadRefused(Exception):
    """Nothing was stored. ``code`` names the reason, ``message`` explains it."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def retake_request(upload):
    """One private request per current photo, derived from its observations."""
    if not upload.is_current or upload.review_excluded:
        return None
    parts = set(
        Review.objects.filter(item__upload=upload, kind=Review.UNREADABLE).values_list(
            "unreadable_part", flat=True
        )
    )
    if not parts:
        return None
    # Replacing either side of a pending comparison would remove the
    # confirmation hold. Never orphan a copy that another account agreed to.
    blocked = (
        # A new photo would count without a reviewer agreeing to the figures.
        upload.contradicted
        or (upload.form_changed and not upload.resolved_photo)
        or upload.disputed_by.filter(
            is_current=True, form_changed=True, resolved_photo="", review_excluded=False
        ).exists()
        or upload.agreements.filter(is_current=True, review_excluded=False).exists()
        or Review.objects.filter(
            item__upload=upload, kind=Review.READING, party__isnull=True
        )
        .exclude(
            votes=upload.votes,
            rejected_votes=upload.rejected_votes,
            disputed_votes=upload.disputed_votes,
        )
        .exists()
    )
    return {
        "part": next(iter(parts)) if len(parts) == 1 else "whole",
        "blocked": blocked,
    }


def _retire_original(upload, original_id):
    original = (
        ResultUpload.objects.select_for_update()
        .filter(
            pk=original_id,
            added_by=upload.added_by,
            polling_station=upload.polling_station,
            race=upload.race,
            is_current=True,
        )
        .first()
    )
    request = retake_request(original) if original else None
    if not request or request["blocked"]:
        raise UploadRefused(
            "retake_unavailable", "This photo cannot be replaced. Refresh the station."
        )
    if not upload.countable or not upload.quality_checked:
        raise UploadRefused(
            "retake_invalid",
            "Check the location, form code and photo quality. The original is still saved.",
        )
    if (upload.votes, upload.rejected_votes, upload.disputed_votes) != (
        original.votes,
        original.rejected_votes,
        original.disputed_votes,
    ):
        raise UploadRefused(
            "retake_changed",
            "A retake must show the same figures. The original is still saved.",
        )
    original.is_current = False
    original.save(update_fields=["is_current"])
    original.review_items.filter(closed_at__isnull=True).update(
        closed_at=timezone.now(), held_by=None, held_until=None
    )


def submit_upload(
    account,
    *,
    station_code,
    race,
    votes,
    rejected_votes,
    disputed_votes,
    quality_checked,
    key,
    photo=None,
    check_id=None,
    fix=None,
    captured_at=None,
    retake_of=None,
):
    """Store an upload, or raise UploadRefused and store nothing.

    The photo is either sent again, or taken from the person's own machine
    reading named by ``check_id``, so the phone does not send it twice.
    ``fix`` is the device's position (a ``results.location.Fix``) or None.
    Returns ``(upload, created)``. A request repeating an earlier ``key``
    returns that upload with ``created`` False.
    """
    earlier = ResultUpload.objects.filter(key=key).first()
    if earlier is not None:
        return _replay(earlier, account)

    station = (
        PollingStation.objects.select_related(
            "polling_center__ward__constituency__county"
        )
        .filter(code=station_code)
        .first()
    )
    if station is None:
        raise UploadRefused("station_not_found", "Polling station not found.")
    _check_account(account, station)

    found = race_from(race)
    if found is None:
        raise UploadRefused("unknown_race", "Unknown race.")
    if retake_of is None:
        _check_not_uploaded(account, station, found.key)
    check = None
    form_changed = False
    comparison = None
    disputes = None
    if check_id is not None:
        check = _usable_check(check_id, account, station, found.key)
        comparison = machine_checks.comparison_of(check)
        form_changed = _form_changed(comparison)
        disputes = comparison.reference if comparison else None
        photo = check.photo.open("rb")
    _check_photo(photo)
    _check_tally(votes, candidates_for(station, found))
    _check_total(votes, rejected_votes, disputed_votes, station)
    if retake_of is None:
        _check_not_same_as_earlier(
            account, station, found.key, votes, rejected_votes, disputed_votes
        )
    location = grade_location(fix, account, station)
    if check is not None:
        # Read when the photo was checked; the same photo gives the same code.
        qr_value, qr_result = check.server_qr_value, check.server_qr_result
    else:
        qr_value, qr_result = _check_qr(photo, station, found.key)

    upload = ResultUpload(
        key=key,
        added_by=account,
        polling_station=station,
        race=found.key,
        votes={str(k): v for k, v in votes.items()},
        rejected_votes=rejected_votes,
        disputed_votes=disputed_votes,
        quality_checked=quality_checked,
        location_grade=location.grade,
        fix_accuracy_m=fix.accuracy_m if fix else None,
        distance_to_centre_m=location.distance_m,
        server_qr_result=qr_result,
        server_qr_value=qr_value,
        captured_at=captured_at,
        form_changed=form_changed,
        disputes=disputes,
    )
    # An upload that cannot count anyway costs its uploader no strike.
    upload.contradicted = upload.countable and _contradicted(
        comparison, upload.votes, rejected_votes, disputed_votes
    )
    return _store(upload, photo, fix, check, retake_of)


def _form_changed(comparison):
    """Whether the compared photo shows an earlier upload's sheet with a
    figure changed. Refused while the comparison is still running, so that
    the answer is known before the upload is stored."""
    if comparison is None:
        return False
    if comparison.status == MachineCheck.RUNNING:
        raise UploadRefused(
            "check_running",
            "Your photo is still being checked. Wait a moment, then submit.",
        )
    return comparison.outcome == comparing.FORM_CHANGED


def _contradicted(comparison, votes, rejected, disputed):
    """The photo shows the same sheet as the earlier upload it was compared
    with, with no figure changed, yet the typed figures differ from it."""
    if comparison is None or comparison.outcome not in (
        comparing.SAME_FORM,
        comparing.SAME_FORM_WITH_ADDITIONS,
    ):
        return False
    earlier = comparison.reference
    return (
        earlier.votes != votes
        or earlier.rejected_votes != rejected
        or earlier.disputed_votes != disputed
    )


def strikes_of(account):
    return Strike.objects.filter(account=account, removed_at__isnull=True).count()


def retire_contradicted(account, upload_id):
    """The uploader enters the figures again: the contradicted upload stops
    being current and leaves the review queue, and its strike stays."""
    with transaction.atomic():
        updated = ResultUpload.objects.filter(
            pk=upload_id, added_by=account, contradicted=True, is_current=True
        ).update(is_current=False)
        if updated:
            ReviewItem.objects.filter(
                upload_id=upload_id, closed_at__isnull=True
            ).update(closed_at=timezone.now(), held_by=None, held_until=None)
    return bool(updated)


def printed_stream(upload):
    """The stream at the same centre whose code the form's QR code holds,
    for an upload filed under another stream; else None."""
    if upload.server_qr_result != OTHER_STREAM:
        return None
    return PollingStation.objects.filter(
        code=upload.server_qr_value[:15],
        polling_center_id=upload.polling_station.polling_center_id,
    ).first()


def move_to_printed_stream(account, upload_id):
    """File the uploader's form under the stream its QR code names, with the
    same photo and tally. The first upload is kept and is not current.
    Returns the new upload, or raises UploadRefused."""
    upload = ResultUpload.objects.filter(
        pk=upload_id, added_by=account, is_current=True
    ).first()
    station = printed_stream(upload) if upload is not None else None
    if station is None:
        raise UploadRefused("not_movable", "This upload cannot be moved.")
    _check_account(account, station)
    _check_not_uploaded(account, station, upload.race)
    votes, rejected, disputed = (
        upload.votes,
        upload.rejected_votes,
        upload.disputed_votes,
    )
    _check_total(votes, rejected, disputed, station)
    _check_not_same_as_earlier(account, station, upload.race, votes, rejected, disputed)
    moved = ResultUpload(
        key=uuid.uuid4(),
        added_by=account,
        polling_station=station,
        race=upload.race,
        votes=votes,
        rejected_votes=rejected,
        disputed_votes=disputed,
        quality_checked=upload.quality_checked,
        location_grade=upload.location_grade,
        fix_accuracy_m=upload.fix_accuracy_m,
        distance_to_centre_m=upload.distance_to_centre_m,
        server_qr_result=MATCH,
        server_qr_value=upload.server_qr_value,
        captured_at=upload.captured_at,
    )
    with transaction.atomic():
        ResultUpload.objects.filter(pk=upload.pk).update(is_current=False)
        with upload.photo.open("rb") as stored:
            photo = ContentFile(stored.read(), name="photo.jpg")
        moved, _ = _store(moved, photo, None, None)
    confirmation.refresh(upload.polling_station, upload.race)
    return moved


def submit_agreement(
    account, *, check_id, quality_checked, key, fix=None, captured_at=None
):
    """Store an agreement with an earlier upload, or raise UploadRefused.

    ``check_id`` names the person's reading of their photo, made with the
    earlier upload as reference. It is stored only when the reading and the
    comparison found the photo agrees. Nothing is typed: the tally is copied
    from the earlier upload. Returns ``(upload, created)``.
    """
    earlier = ResultUpload.objects.filter(key=key).first()
    if earlier is not None:
        return _replay(earlier, account)

    check = (
        MachineCheck.objects.select_related(
            "polling_station__polling_center__ward", "reference"
        )
        .filter(
            pk=check_id,
            account=account,
            kind=MachineCheck.READ,
            reference__isnull=False,
            upload__isnull=True,
        )
        .first()
    )
    if check is None or not check.photo:
        raise UploadRefused(
            "check_not_usable", "This photo cannot be used. Take the photo again."
        )
    station = check.polling_station
    _check_account(account, station)
    _check_not_uploaded(account, station, check.race)
    if machine_checks.for_phone(check)["outcome"] != machine_checks.AGREES:
        raise UploadRefused(
            "not_agreed", "Your photo does not match the uploaded form."
        )
    reference = check.reference
    # It may have stopped counting while the photo was checked.
    if not (reference.is_current and reference.countable):
        raise UploadRefused(
            "reference_not_usable", "The upload you agree with can no longer be used."
        )
    location = grade_location(fix, account, station)
    upload = ResultUpload(
        key=key,
        added_by=account,
        polling_station=station,
        race=check.race,
        votes=dict(reference.votes),
        rejected_votes=reference.rejected_votes,
        disputed_votes=reference.disputed_votes,
        agrees_with=reference,
        quality_checked=quality_checked,
        location_grade=location.grade,
        fix_accuracy_m=fix.accuracy_m if fix else None,
        distance_to_centre_m=location.distance_m,
        server_qr_result=check.server_qr_result,
        server_qr_value=check.server_qr_value,
        captured_at=captured_at,
    )
    return _store(upload, check.photo.open("rb"), fix, check)


def _store(upload, photo, fix, check, retake_of=None):
    """Write the files and the row together, and link the reading."""
    account, station, race = upload.added_by, upload.polling_station, upload.race
    preview = _preview(photo)
    # The files are written first; if the row is not, the files go too.
    upload.photo.save("photo.jpg", photo, save=False)
    try:
        if preview is not None:
            upload.preview.save("preview.jpg", preview, save=False)
        with transaction.atomic():
            PollingStation.objects.select_for_update().get(pk=station.pk)
            if retake_of:
                _retire_original(upload, retake_of)
            reference = upload.agrees_with or upload.disputes
            if reference:
                reference.refresh_from_db()
                if not reference.is_current or not reference.countable:
                    raise UploadRefused(
                        "reference_changed", "The earlier photo changed. Check again."
                    )
            upload.save(force_insert=True)
            if fix is not None:
                UploadDeviceFix.objects.create(upload=upload, point=fix.point)
            if check is not None and not _link(check, upload):
                raise UploadRefused(
                    "check_not_usable", "This photo has already been uploaded."
                )
            if upload.form_changed:
                review.add_item(upload, ReviewItem.CHANGED_FORM)
                review.add_item(upload.disputes, ReviewItem.DIFFERENT_READING)
            elif check is not None and check.kind == MachineCheck.READ:
                reason = review.OUTCOME_REASONS.get(check.outcome)
                if any(
                    a["field"] in reading.TALLY_FIELDS
                    for a in (check.reply or {}).get("alterations", [])
                ):
                    reason = ReviewItem.CHANGED_FIGURE
                if reason:
                    review.add_item(upload, reason)
            if upload.contradicted:
                Strike.objects.create(account=account, upload=upload)
                review.add_item(upload, ReviewItem.CONTRADICTED)
            if retake_of and not upload.review_items.exists():
                review.add_item(upload, ReviewItem.UPLOADER_ASKED)
            if upload.countable:
                confirmation.refresh(station, race)
    except Exception as error:
        upload.photo.delete(save=False)
        if upload.preview:
            upload.preview.delete(save=False)
        if isinstance(error, IntegrityError) or retake_of:
            # The same request arrived twice at once and the other one won.
            earlier = ResultUpload.objects.filter(key=upload.key).first()
            if earlier is not None:
                return _replay(earlier, account)
            if not isinstance(error, IntegrityError):
                raise
            # Two different uploads for one station and race arrived at once.
            _check_not_uploaded(account, station, race)
        raise
    machine_checks.checks_log.info(
        "upload saved",
        extra={
            "upload_id": str(upload.id),
            "check_id": str(check.id) if check is not None else None,
            "station": station.code,
            "race": race,
            "agrees_with": (
                str(upload.agrees_with_id) if upload.agrees_with_id else None
            ),
            "form_changed": upload.form_changed,
            "contradicted": upload.contradicted,
            "location_grade": upload.location_grade,
            "qr": upload.server_qr_result,
            "countable": upload.countable,
        },
    )
    return upload, True


def _usable_check(check_id, account, station, race):
    """The person's own reading of a photo for this station and race.

    Its photo is gone when it was blocked or was not a results form.
    """
    check = MachineCheck.objects.filter(
        pk=check_id,
        account=account,
        polling_station=station,
        race=race,
        upload__isnull=True,
    ).first()
    if check is None or not check.photo:
        raise UploadRefused(
            "check_not_usable", "This photo cannot be used. Take the photo again."
        )
    return check


def _link(check, upload):
    """Link the reading to its upload, unless another upload took it first."""
    return bool(
        MachineCheck.objects.filter(pk=check.pk, upload__isnull=True).update(
            upload=upload
        )
    )


def _check_not_uploaded(account, station, race):
    """Only an explicit, authorized retake can replace an upload."""
    if ResultUpload.objects.filter(
        added_by=account, polling_station=station, race=race, is_current=True
    ).exists():
        raise UploadRefused(
            "already_uploaded",
            "You have already uploaded this form for this station.",
        )


def _check_not_same_as_earlier(account, station, race, votes, rejected, disputed):
    """While a station waits, a person who disagrees must send other counts.
    The same counts as an earlier upload are refused: the person taps Agree
    instead. Once a tally is confirmed, the same counts add a support."""
    latest = confirmation.current(station, race)
    if latest is not None and latest.state != ResultState.WAITING:
        return
    typed = {str(k): v for k, v in votes.items()}
    earlier = ResultUpload.objects.filter(
        polling_station=station, race=race, is_current=True, agrees_with__isnull=True
    ).exclude(added_by=account)
    for upload in earlier:
        if (
            upload.countable
            and upload.votes == typed
            and upload.rejected_votes == rejected
            and upload.disputed_votes == disputed
        ):
            raise UploadRefused(
                "same_as_earlier",
                "Your results are the same as an upload already made for this "
                "form. Tap Agree instead.",
            )


def _replay(earlier, account):
    if earlier.added_by_id != account.pk:
        raise UploadRefused("key_used", "This upload identifier is already used.")
    return earlier, False


def _check_account(account, station):
    if not account.is_phone_verified:
        raise UploadRefused("not_allowed", "Verify your phone number to upload.")
    if strikes_of(account) >= STRIKE_LIMIT:
        raise UploadRefused(
            "suspended",
            "Your account cannot upload for now. Our team will review it.",
        )
    if account.role in WARD_LIMITED_ROLES:
        home = account.polling_center
        if home is None or home.ward_id != station.polling_center.ward_id:
            raise UploadRefused(
                "not_allowed", "You can upload only for stations in your ward."
            )


def _check_photo(photo):
    if photo.size > settings.RESULT_UPLOAD_MAX_PHOTO_BYTES:
        limit = settings.RESULT_UPLOAD_MAX_PHOTO_BYTES // (1024 * 1024)
        raise UploadRefused("photo_too_large", f"The photo is larger than {limit} MB.")
    try:
        with Image.open(photo) as image:
            if image.format != "JPEG":
                raise UploadRefused("not_jpeg", "The photo must be a JPEG.")
            width, height = image.size
            if min(width, height) < MIN_SHORT_SIDE_PX:
                raise UploadRefused("photo_pixels", "The photo is too small to read.")
            if width * height > MAX_PIXELS:
                raise UploadRefused("photo_pixels", "The photo has too many pixels.")
            # Decoding at an eighth of the size still reads every byte, so a
            # cut-off or corrupt file fails here, in about a tenth of a second.
            image.draft("RGB", (width // 8, height // 8))
            image.load()
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        OSError,
        SyntaxError,
        ValueError,
    ):
        raise UploadRefused("not_jpeg", "The photo must be a whole JPEG.")
    finally:
        photo.seek(0)


def _check_qr(photo, station, race_key):
    """The form code read from the photo and how it compares, never raising.

    A reader that fails leaves the upload not checked, and it still counts.
    """
    try:
        value = read_qr(photo)
        return value or "", classify(value, station, race_key)
    except Exception:
        logger.exception("QR check failed for station %s", station.code)
        return "", NOT_CHECKED


def _preview(photo):
    """A smaller copy of the photo, or None when it is already small.

    A photo already small, often from a low-end phone, is never compressed a
    second time.
    """
    try:
        with Image.open(photo) as image:
            if max(image.size) <= PREVIEW_LONG_SIDE_PX:
                return None
            image.thumbnail((PREVIEW_LONG_SIDE_PX, PREVIEW_LONG_SIDE_PX))
            # The copy carries no EXIF, so turn it the way the phone held it.
            copy = ImageOps.exif_transpose(image).convert("RGB")
    finally:
        photo.seek(0)
    buffer = io.BytesIO()
    copy.save(buffer, "JPEG", quality=85)
    return ContentFile(buffer.getvalue())


def _check_total(votes, rejected_votes, disputed_votes, station):
    limit = max(STREAM_VOTER_LIMIT, station.registered_voters or 0)
    if sum(votes.values()) + rejected_votes + disputed_votes > limit:
        raise UploadRefused(
            "too_many_votes",
            f"The counts add up to more than {limit}, the most voters this "
            "station can have.",
        )


def _check_tally(votes, candidates):
    expected = {str(pk) for pk in candidates.values_list("pk", flat=True)}
    given = {str(k) for k in votes}
    if given - expected:
        raise UploadRefused("invalid_tally", "The tally names an unknown candidate.")
    if expected - given:
        raise UploadRefused("invalid_tally", "The tally is missing a candidate.")
    for count in votes.values():
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise UploadRefused(
                "invalid_tally", "Every count must be a whole number of 0 or more."
            )
