from django.conf import settings
from django.http import Http404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import WEB_AND_NATIVE_AUTHENTICATION

# Only party agents and observers are allowed in the room during the
# count, so only they may stream. Staff may stream to test.
STREAMING_ROLES = {"party_agent", "observer"}


def may_stream(user):
    return user.is_staff or user.role in STREAMING_ROLES


@method_decorator(never_cache, name="dispatch")
class DevChannelView(APIView):
    """The shared development channel, so the stream key stays out of the app.

    Every signed-in user may watch; only streamers get the ingest URL and
    stream key. Only answers while DEBUG is on. Real streams get their own
    channel from the server once streams are stored.
    """

    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not settings.DEBUG:
            raise Http404
        channel = {"playback_url": settings.AWS_IVS_PLAYBACK_URL, "can_stream": False}
        if may_stream(request.user):
            channel.update(
                can_stream=True,
                ingest_url=settings.AWS_IVS_INGEST_SERVER_URL,
                stream_key=settings.AWS_IVS_STREAM_KEY,
            )
        return Response(channel)
