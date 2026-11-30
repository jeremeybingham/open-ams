# SPDX-License-Identifier: AGPL-3.0-or-later
"""Logins for the load test (#31), on a database filled by ``demo_data``. Never run it on a real install.

Run inside the app container: ``django-admin shell --no-imports < loadtest/prepare.py``, with ``LOADTEST_MEMBERS``
(member logins to make, from people holding a current membership with this association; default 2000),
``LOADTEST_STAFF`` (staff logins, default 20) and ``LOADTEST_PASSWORD`` in the environment. Prints one JSON object on
standard output for the Locust file: the member and staff login addresses (invented demo addresses), each staff
login's TOTP secret, person IDs for the member page and name fragments for the staff search; for the website (#136):
the addresses of its public pages, the contact form, the members-only page and words from page titles for its search.
"""

import json
import os

from allauth.account.models import EmailAddress as LoginAddress
from allauth.mfa.totp.internal.auth import TOTP, generate_totp_secret
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from django.db import transaction
from wagtail.models import Page

from open_ams.memberships.models import HOLDING
from open_ams.people.federation import this_association
from open_ams.people.models import Person
from open_ams.website.models import FormPage, MembersOnly

User = get_user_model()
members_wanted = int(os.environ.get("LOADTEST_MEMBERS") or 2000)
staff_wanted = int(os.environ.get("LOADTEST_STAFF") or 20)
password_hash = make_password(os.environ["LOADTEST_PASSWORD"])  # hashed once, shared: hashing 2,000 takes minutes

with transaction.atomic():
    people = list(
        Person.objects.filter(
            member_number__isnull=False,
            account__isnull=True,
            memberships__status__in=HOLDING,
            memberships__association=this_association(),
        )
        .distinct()
        .order_by("member_number")[:members_wanted]
    )
    members = []
    for number, person in enumerate(people, start=1):
        email = f"load-member-{number}@example.org"
        person.account = User.objects.create(email=email, password=password_hash)
        person.save(update_fields=["account", "updated_at"])
        LoginAddress.objects.update_or_create(
            user=person.account, email=email, defaults={"verified": True, "primary": True}
        )
        members.append(email)

    executive = Group.objects.get(role__starter="executive")
    staff = []
    for number in range(1, staff_wanted + 1):
        email = f"load-staff-{number}@example.org"
        user = User.objects.create(email=email, password=password_hash, is_staff=True)
        user.groups.add(executive)
        LoginAddress.objects.update_or_create(user=user, email=email, defaults={"verified": True, "primary": True})
        secret = generate_totp_secret()
        TOTP.activate(user, secret)
        staff.append({"email": email, "totp": secret})

person_ids = list(Person.objects.order_by("?").values_list("pk", flat=True)[:2000])
names = sorted({name[:4] for name in Person.objects.values_list("family_name", flat=True)[:5000] if len(name) >= 4})
public = [page for page in Page.objects.live().public().specific() if page.depth > 1]
form = FormPage.objects.live().first()
members_only = MembersOnly.objects.select_related("page").first()
words = sorted({word.lower() for page in public for word in page.title.split() if len(word) >= 5})
website = {
    "pages": [page.get_url() for page in public if not isinstance(page, FormPage)],
    "form": form.get_url() if form else None,
    "members_only": members_only.page.get_url() if members_only else None,
    "search": words,
}
print(json.dumps({"members": members, "staff": staff, "person_ids": person_ids, "search": names, "website": website}))
