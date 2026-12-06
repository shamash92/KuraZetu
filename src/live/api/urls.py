from django.urls import path

from live.api.views import DevChannelView

urlpatterns = [
    path("dev-channel/", DevChannelView.as_view(), name="live_dev_channel_api"),
]
