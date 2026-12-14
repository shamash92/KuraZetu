from rest_framework.fields import SerializerMethodField
from rest_framework.serializers import ModelSerializer
from rest_framework_gis.serializers import (
    GeoFeatureModelSerializer,
    GeometrySerializerMethodField,
)

from stations.models import (
    Constituency,
    County,
    PollingCenter,
    PollingCenterVerification,
    PollingStation,
    Ward,
)


class _SimplifiedBoundaryMixin:
    def get_boundary(self, obj):
        if hasattr(obj, "boundary_simplified"):
            return obj.boundary_simplified
        return obj.boundary


class CountySerializer(_SimplifiedBoundaryMixin, GeoFeatureModelSerializer):
    boundary = GeometrySerializerMethodField()

    class Meta:
        model = County
        geo_field = "boundary"
        fields = (
            "id",
            "number",
            "name",
            "boundary",
        )


class ConstituencySerializer(_SimplifiedBoundaryMixin, GeoFeatureModelSerializer):
    boundary = GeometrySerializerMethodField()

    class Meta:
        model = Constituency
        geo_field = "boundary"
        fields = (
            "id",
            "name",
            "county",
            "number",
            "boundary",
        )


class WardSerializer(_SimplifiedBoundaryMixin, GeoFeatureModelSerializer):
    boundary = GeometrySerializerMethodField()

    class Meta:
        model = Ward
        geo_field = "boundary"
        fields = (
            "id",
            "name",
            "number",
            "boundary",
        )


class PollingCenterSerializer(GeoFeatureModelSerializer):
    class Meta:
        model = PollingCenter
        geo_field = "pin_location"
        fields = (
            "id",
            "name",
            "code",
            "ward",
            "pin_location",
            "radius",
            "pin_location_error",
            "is_verified",
        )


class PollingCenterBoundarySerializer(GeoFeatureModelSerializer):

    ward = SerializerMethodField()
    ward_number = SerializerMethodField()
    constituency = SerializerMethodField()
    county = SerializerMethodField()
    is_unlocated = SerializerMethodField()

    def get_ward(self, obj):
        return obj.ward.name if obj.ward else None

    def get_ward_number(self, obj):
        return obj.ward.number if obj.ward else None

    def get_constituency(self, obj):
        return obj.ward.constituency.name if obj.ward else None

    def get_county(self, obj):
        return obj.ward.constituency.county.name if obj.ward else None

    ward_boundary = SerializerMethodField()

    def get_is_unlocated(self, obj):
        return obj.pin_location is None

    def get_ward_boundary(self, obj):
        # GeoJSON of the ward polygon so the client can draw the outline,
        # clamp the map, and warn when a pin falls outside it.
        import json

        if obj.ward_id and obj.ward.boundary:
            return json.loads(obj.ward.boundary.geojson)
        return None

    class Meta:
        model = PollingCenter
        geo_field = "boundary"
        fields = (
            "id",
            "name",
            "code",
            "ward",
            "ward_number",
            "ward_boundary",
            "constituency",
            "county",
            "pin_location",
            "radius",
            "pin_location_error",
            "is_verified",
            "is_unlocated",
            "location_upvotes",
        )


class PollingStationSerializer(ModelSerializer):
    class Meta:
        model = PollingStation
        fields = (
            "code",
            "stream_number",
            "registered_voters",
            "date_created",
            "date_modified",
            "is_verified",
        )


class CommunityNotesPollingCenterSerializer(ModelSerializer):
    ward = SerializerMethodField()
    constituency = SerializerMethodField()
    county = SerializerMethodField()

    def get_ward(self, obj):
        return obj.ward.name if obj.ward else None

    def get_constituency(self, obj):
        return obj.ward.constituency.name if obj.ward else None

    def get_county(self, obj):
        return obj.ward.constituency.county.name if obj.ward else None

    class Meta:
        model = PollingCenter
        fields = (
            "id",
            "name",
            "code",
            "ward",
            "constituency",
            "county",
            "is_outside_ward_boundary",
        )


class PartiallyVerifiedPollingCenterBoundarySerializer(GeoFeatureModelSerializer):

    name = SerializerMethodField()
    suggested_by = SerializerMethodField()
    suggested_on = SerializerMethodField()
    comment = SerializerMethodField()

    def get_name(self, obj):
        return obj.polling_center.name if obj.polling_center else None

    def get_suggested_by(self, obj):
        # AI suggestions are credited to the model; citizens get a masked handle.
        if obj.ai_suggestion:
            return obj.ai_model or "AI model"
        from stations.verification import mask_handle

        return mask_handle(obj.verified_by)

    def get_suggested_on(self, obj):
        return obj.date_modified.isoformat() if obj.date_modified else None

    def get_comment(self, obj):
        return obj.comments

    class Meta:
        model = PollingCenterVerification
        geo_field = "boundary"
        fields = (
            "id",
            "polling_center",
            "name",
            "pin_location",
            "radius",
            "suggested_by",
            "suggested_on",
            "comment",
            "ai_suggestion",
            "ai_model",
            "nominatim",
            "is_outlier",
            "is_outside_ward_boundary",
            "is_upvote",
        )


class PollingStationInfoSerializer(ModelSerializer):
    polling_center = SerializerMethodField()

    def get_polling_center(self, obj):
        return obj.polling_center.name if obj.polling_center else None

    ward = SerializerMethodField()
    constituency = SerializerMethodField()
    county = SerializerMethodField()

    def _ward(self, obj):
        return obj.polling_center.ward if obj.polling_center else None

    def get_ward(self, obj):
        ward = self._ward(obj)
        return ward.name if ward else None

    def get_constituency(self, obj):
        ward = self._ward(obj)
        return ward.constituency.name if ward else None

    def get_county(self, obj):
        ward = self._ward(obj)
        return ward.constituency.county.name if ward else None

    is_outside_ward_boundary = SerializerMethodField()

    def get_is_outside_ward_boundary(self, obj):
        return bool(obj.polling_center and obj.polling_center.is_outside_ward_boundary)

    class Meta:
        model = PollingStation
        fields = (
            "polling_center",
            "ward",
            "constituency",
            "county",
            "stream_number",
            "code",
            "registered_voters",
            "is_verified",
            "is_outside_ward_boundary",
        )
