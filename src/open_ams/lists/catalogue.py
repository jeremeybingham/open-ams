# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the lists module offers for reporting (D-0070, D-0170): people's tags, so a list can filter on them
(``tags.tag_code`` from people). Keys are public: never rename one without keeping the old key in ``former_keys``."""

from django.utils.translation import gettext_lazy as _

from open_ams.reporting import Field, Relation, Source, extend, register

register(
    Source(
        key="person_tags",
        model="lists.PersonTag",
        label=_("People's tags"),
        permission="lists.view_persontag",
        fields=(
            Field("tag", path="tag__label", label=_("tag"), groupable=True, personal=False),
            Field("tag_code", path="tag__code", label=_("tag code"), groupable=True, personal=False),
            Field("added_at", personal=False),
        ),
        relations=(Relation("person", target="people", label=_("person")),),
    )
)
extend("people", relations=(Relation("tags", target="person_tags", label=_("tags"), many=True),))
