from rest_framework import serializers
from rest_framework.generics import ListAPIView
from rest_framework.test import APIRequestFactory

from stations.models import County


class _CountyNameSerializer(serializers.ModelSerializer):
    class Meta:
        model = County
        fields = ("id", "name", "number")


class _DefaultPaginatedListView(ListAPIView):
    queryset = County.objects.order_by("number")
    serializer_class = _CountyNameSerializer


def test_default_drf_list_view_bounds_results_to_page_size(db):
    County.objects.bulk_create(
        [
            County(name=f"County {i}", slug=f"county-{i}", number=1000 + i)
            for i in range(125)
        ]
    )

    request = APIRequestFactory().get("/counties/")
    response = _DefaultPaginatedListView.as_view()(request)

    assert response.status_code == 200
    assert response.data["count"] == 125
    assert len(response.data["results"]) == 100
    assert response.data["next"] is not None
    assert response.data["previous"] is None
