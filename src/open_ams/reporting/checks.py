# SPDX-License-Identifier: AGPL-3.0-or-later
"""Checks of the catalogue against the models: a Django system check, and the generated test for each field."""

from typing import Any

from django.core import checks
from django.db.models import Count, Sum

from open_ams.reporting.catalogue import Catalogue, CatalogueError, FieldType, _model_field

SUMMABLE = {FieldType.INTEGER, FieldType.DECIMAL, FieldType.MONEY}


def problems(catalogue: Catalogue) -> list[str]:
    """Everything wrong with the registrations: models, lookups, relation targets, types."""
    found: list[str] = []
    for source in catalogue.sources():
        try:
            model = source.get_model()
        except LookupError, ValueError:
            found.append(f"source {source.key!r}: no model {source.model!r}")
            continue
        for relation in source.relations:
            try:
                target = catalogue.source(relation.target)
            except CatalogueError:
                found.append(f"{source.key}.{relation.key}: no target source {relation.target!r}")
                continue
            try:
                end = _model_field(model, relation.lookup).related_model
            except Exception as error:
                found.append(f"{source.key}.{relation.key}: {error}")
                continue
            if end is None or not issubclass(end, target.get_model()):
                reached = getattr(end, "__name__", "no model")
                found.append(f"{source.key}.{relation.key}: leads to {reached}, not to {target.key!r}")
        for item in source.fields:
            try:
                resolved = catalogue.resolve(source.key, item.key)
            except Exception as error:
                found.append(f"{source.key}.{item.key}: {error}")
                continue
            if item.summable and resolved.type not in SUMMABLE:
                found.append(f"{source.key}.{item.key}: a {resolved.type} field cannot be summed")
    return found


@checks.register()
def check_catalogue(app_configs: Any = None, **kwargs: Any) -> list[checks.CheckMessage]:
    from open_ams.reporting import catalogue

    return [checks.Error(text, id="reporting.E001") for text in problems(catalogue)]


def check_field(catalogue: Catalogue, source_key: str, path: str) -> None:
    """Run a field through a filter, a grouping, a sum and an export, as the generated per-field test does (D-0070).

    Needs the database. The queries run for real, so a broken lookup or expression fails here, not in a report.
    """
    resolved = catalogue.resolve(source_key, path)
    queryset = resolved.source.get_queryset().annotate(value=resolved.expression())
    if resolved.field.filterable:
        list(queryset.filter(value__isnull=False)[:1])
    if resolved.field.groupable:
        list(queryset.values("value").annotate(rows=Count("pk")).order_by("value")[:1])
    if resolved.field.summable:
        queryset.aggregate(total=Sum("value"))
    list(queryset.values_list("pk", "value")[:1])
