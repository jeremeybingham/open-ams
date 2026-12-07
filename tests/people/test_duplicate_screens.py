# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff screens for duplicates and merging (#185). Posted with CSRF checks on (#119). Names are invented."""

import pytest
from django.urls import reverse

from open_ams.people.models import ContactKind, ContactType, DuplicatePair, EmailAddress, Person, PersonMerge
from tests.people.test_staff_edit import post, staff_client

pytestmark = pytest.mark.django_db


@pytest.fixture
def pair() -> DuplicatePair:
    a = Person.objects.create(given_name="Ada", family_name="Quill", member_number="1001", prefix="Dr")
    b = Person.objects.create(given_name="Adah", family_name="Quill", prefix="Prof", suffix="Jr")
    EmailAddress.objects.create(person=b, email="adah@example.org", type=_email_type())
    return DuplicatePair.objects.create(person_a=a, person_b=b, similar_name=True)


def _email_type():
    return ContactType.objects.filter(kind=ContactKind.EMAIL).first()


def compare(pair: DuplicatePair) -> str:
    return reverse("open_ams_people:merge", args=[pair.person_a_id, pair.person_b_id])


def test_the_list_shows_open_pairs_oldest_first_with_a_link(pair):
    other = DuplicatePair.objects.create(
        person_a=Person.objects.create(given_name="Cy", family_name="Vale"),
        person_b=Person.objects.create(given_name="Cyd", family_name="Vale"),
        same_phone=True,
    )
    DuplicatePair.objects.create(
        person_a=Person.objects.create(given_name="Di"),
        person_b=Person.objects.create(given_name="Dee"),
        status=DuplicatePair.Status.DISMISSED,
    )
    page = staff_client("membership").get(reverse("open_ams_people:duplicates")).text
    assert compare(pair) in page and compare(other) in page
    assert page.index(compare(pair)) < page.index(compare(other))
    assert "Dee" not in page and "similar name" in page and "same phone" in page


def test_merge_keeps_the_chosen_record_and_the_chosen_values(pair):
    client = staff_client("membership")
    page = client.get(compare(pair)).text
    assert "Dr" in page and "Prof" in page and "Jr" in page
    done = post(client, compare(pair), {"survivor": "a", "field.prefix": "b"})
    assert done.status_code == 302 and done.url == reverse("open_ams_people:member", args=[pair.person_a_id])
    survivor = Person.objects.get(pk=pair.person_a_id)
    assert (survivor.prefix, survivor.suffix, survivor.member_number) == ("Prof", "Jr", "1001")
    assert not Person.objects.filter(pk=pair.person_b_id).exists()
    assert EmailAddress.objects.get(email="adah@example.org").person == survivor
    assert PersonMerge.objects.filter(survivor=survivor).exists()


def test_merge_can_keep_the_second_record_and_its_values(pair):
    done = post(staff_client("membership"), compare(pair), {"survivor": "b", "field.prefix": "b"})
    assert done.status_code == 302
    survivor = Person.objects.get(pk=pair.person_b_id)
    assert (survivor.prefix, survivor.member_number) == ("Prof", "1001")
    assert not Person.objects.filter(pk=pair.person_a_id).exists()


def test_the_compare_page_says_how_many_repeats_will_be_dropped(pair):
    EmailAddress.objects.create(person=pair.person_a, email="Adah@example.org", type=_email_type())
    page = staff_client("membership").get(compare(pair))
    assert [(str(r["label"]), r["dropped"]) for r in page.context["counts"]] == [("email addresses", "1")]
    assert "Repeats dropped" in page.text


def test_not_a_duplicate_dismisses_the_pair(pair):
    done = post(staff_client("membership"), compare(pair), {"dismiss": "1"})
    assert done.status_code == 302 and done.url == reverse("open_ams_people:duplicates")
    pair.refresh_from_db()
    assert pair.status == DuplicatePair.Status.DISMISSED and pair.decided_by is not None
    assert Person.objects.count() == 2


def test_a_refused_merge_is_explained_on_the_page(pair):
    from django.contrib.auth import get_user_model

    users = get_user_model().objects.create(email="x@example.org")
    users2 = get_user_model().objects.create(email="y@example.org")
    Person.objects.filter(pk=pair.person_a_id).update(account=users)
    Person.objects.filter(pk=pair.person_b_id).update(account=users2)
    result = post(staff_client("membership"), compare(pair), {"survivor": "a"})
    assert result.status_code == 200 and "Both people have a login" in result.text
    assert Person.objects.count() == 2


def test_no_choice_of_record_does_nothing(pair):
    result = post(staff_client("membership"), compare(pair), {})
    assert result.status_code == 200 and Person.objects.count() == 2


def test_read_only_staff_cannot_merge_or_dismiss(pair):
    client = staff_client("read_only", name="viewer")
    assert client.get(reverse("open_ams_people:duplicates")).status_code == 200
    client.get(compare(pair))
    assert Person.objects.count() == 2 and DuplicatePair.objects.get().status == DuplicatePair.Status.OPEN
    assert client.get(compare(pair)).status_code != 200


def test_merge_with_searches_and_links_to_the_compare_screen(pair):
    client = staff_client("membership")
    member = client.get(reverse("open_ams_people:member", args=[pair.person_a_id])).text
    url = reverse("open_ams_people:merge_with", args=[pair.person_a_id])
    assert url in member
    found = client.get(url, {"q": "Adah"}).text
    assert compare(pair) in found
    assert "Nobody found" in client.get(url, {"q": "zzzz"}).text


def test_the_same_person_twice_is_not_found(pair):
    url = reverse("open_ams_people:merge", args=[pair.person_a_id, pair.person_a_id])
    assert staff_client("membership").get(url).status_code == 404
