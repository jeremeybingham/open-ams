# SPDX-License-Identifier: AGPL-3.0-or-later
"""The reporting catalogue: what can be reported on (D-0070, D-0101, D-0131).

Saved lists, reports, dashboards, work queues, exports and the permission service's field policy all read this one
catalogue. A module declares its sources in its own ``catalogue.py``, which is imported at start-up::

    from django.utils.translation import gettext_lazy as _
    from open_ams.reporting import Field, FieldType, Relation, Source, register

    register(
        Source(
            key="memberships",
            model="memberships.Membership",
            label=_("Memberships"),
            fields=(
                Field("status", groupable=True, personal=False),
                Field("dues", type=FieldType.MONEY, summable=True, permission="billing.view_money"),
            ),
            relations=(Relation("person", target="people"),),
        )
    )

A layer adds fields to a core source with ``extend("people", fields=...)``. ``resolve("memberships",
"person.last_name")`` gives the ORM expression, the type and label, the permissions needed and the sensitive and
personal flags. ``manage.py check`` checks every registration against the models; ``checks.check_field`` is the
generated test each field gets.
"""

from open_ams.reporting.catalogue import (
    Catalogue,
    CatalogueError,
    Field,
    FieldType,
    Relation,
    ResolvedField,
    Source,
)

catalogue = Catalogue()
register = catalogue.register
extend = catalogue.extend
resolve = catalogue.resolve

__all__ = [
    "Catalogue",
    "CatalogueError",
    "Field",
    "FieldType",
    "Relation",
    "ResolvedField",
    "Source",
    "catalogue",
    "extend",
    "register",
    "resolve",
]
