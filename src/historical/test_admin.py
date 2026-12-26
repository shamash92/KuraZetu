from django.contrib.auth import get_user_model
from django.urls import reverse

import pytest
from django_otp import DEVICE_ID_SESSION_KEY
from rest_framework.test import APIClient

from historical.models import (
    Aspirant2017,
    GovernorResults,
    MCAResults,
    MPResults,
    PresidentialResults,
    SenatorResults,
    WomenRepResults,
)
from results.models import Party
from stations.models import Constituency, County, Ward

User = get_user_model()

pytestmark = pytest.mark.django_db


def _staff_client():
    user = User.objects.create_superuser(phone_number="+254700000019", password="pw")
    client = APIClient()
    client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
    device = user.totpdevice_set.create(name="phone", confirmed=True)
    session = client.session
    session[DEVICE_ID_SESSION_KEY] = device.persistent_id
    session.save()
    return client


@pytest.mark.parametrize(
    "model, url_name, level, area_field, area_query, extra",
    [
        (
            PresidentialResults,
            "admin:historical_presidentialresults_changelist",
            "president",
            "county",
            "Nakuru",
            {
                "registered_voters": 1000,
                "total_valid_votes": 800,
                "rejected_ballots": 20,
            },
        ),
        (
            GovernorResults,
            "admin:historical_governorresults_changelist",
            "governor",
            "county",
            "Nakuru",
            {"needs_running_mate": True},
        ),
        (
            SenatorResults,
            "admin:historical_senatorresults_changelist",
            "senator",
            "county",
            "Nakuru",
            {},
        ),
        (
            WomenRepResults,
            "admin:historical_womenrepresults_changelist",
            "women_rep",
            "county",
            "Nakuru",
            {},
        ),
        (
            MPResults,
            "admin:historical_mpresults_changelist",
            "mp",
            "constituency",
            "Naivasha",
            {},
        ),
        (
            MCAResults,
            "admin:historical_mcaresults_changelist",
            "mca",
            "ward",
            "Biashara",
            {},
        ),
    ],
)
def test_historical_results_admin_searches_by_area_and_aspirant_name(
    model, url_name, level, area_field, area_query, extra
):
    staff = _staff_client()
    party = Party.objects.create(name="Search Test Party", short_name="STP")
    county_a = County.objects.create(name="Nakuru", number=32)
    county_b = County.objects.create(name="Kisumu", number=42)
    const_a = Constituency.objects.create(name="Naivasha", number=170, county=county_a)
    const_b = Constituency.objects.create(name="Nyando", number=241, county=county_b)
    ward_a = Ward.objects.create(name="Biashara", number=851, constituency=const_a)
    ward_b = Ward.objects.create(name="Awasi", number=1205, constituency=const_b)

    areas_a = {"county": county_a, "constituency": const_a, "ward": ward_a}
    areas_b = {"county": county_b, "constituency": const_b, "ward": ward_b}

    aspirant_area_a = {} if level == "president" else {area_field: areas_a[area_field]}
    aspirant_area_b = {} if level == "president" else {area_field: areas_b[area_field]}

    aspirant_a = Aspirant2017.objects.create(
        first_name="Amina",
        last_name="Wanjiku",
        surname="Karanja",
        level=level,
        party=party,
        year=2017,
        **aspirant_area_a,
    )
    aspirant_b = Aspirant2017.objects.create(
        first_name="Baraka",
        last_name="Ochieng",
        surname="Otieno",
        level=level,
        party=party,
        year=2017,
        **aspirant_area_b,
    )

    extra_a = dict(extra)
    extra_b = dict(extra)
    if extra_a.pop("needs_running_mate", False):
        extra_b.pop("needs_running_mate", False)
        extra_a["running_mate"] = Aspirant2017.objects.create(
            first_name="DeputyA",
            last_name="One",
            surname="MateA",
            level=level,
            party=party,
            year=2017,
            is_running_mate=True,
            **aspirant_area_a,
        )
        extra_b["running_mate"] = Aspirant2017.objects.create(
            first_name="DeputyB",
            last_name="Two",
            surname="MateB",
            level=level,
            party=party,
            year=2017,
            is_running_mate=True,
            **aspirant_area_b,
        )

    expected = model.objects.create(
        **{area_field: areas_a[area_field]},
        aspirant=aspirant_a,
        aspirant_votes=500,
        **extra_a,
    )
    model.objects.create(
        **{area_field: areas_b[area_field]},
        aspirant=aspirant_b,
        aspirant_votes=300,
        **extra_b,
    )

    url = reverse(url_name)
    for query in (area_query, "Amina", "Wanjiku", "Karanja"):
        response = staff.get(url, {"q": query})
        assert response.status_code == 200
        assert list(response.context["cl"].result_list) == [expected]
        body = response.content.decode()
        assert "Karanja" in body
        assert "Otieno" not in body
