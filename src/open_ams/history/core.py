# SPDX-License-Identifier: AGPL-3.0-or-later
"""The public functions of ``open_ams.history``: a thin layer over django-pghistory and Wagtail's audit log.

Models are imported inside the functions: this module loads with the package, before the app registry is ready.
"""

from collections.abc import Callable, Iterable
from typing import Any

import pghistory
from django.db import models


def track(
    *,
    exclude: Iterable[str] = (),
    app_label: str | None = None,
    model_name: str | None = None,
    event_fields: dict[str, models.Field] | None = None,
) -> Callable[[type[models.Model]], type[models.Model]]:
    """Record every insert, update and delete of the decorated model.

    The event model is ``<Model>Event`` in the model's own app, so ``makemigrations`` adds it to that app. A model
    from Django or another package needs ``app_label`` (an app of ours) and ``model_name``. An update that changes
    only ``exclude``d fields records nothing. ``event_fields`` replaces the event model's copy of a field, for a
    field class that cannot be copied as it is (a Wagtail ``ParentalKey`` becomes a plain ``ForeignKey``).
    """
    return pghistory.track(
        pghistory.InsertEvent(),
        pghistory.UpdateEvent(),
        pghistory.DeleteEvent(),
        exclude=list(exclude) or None,
        app_label=app_label,
        model_name=model_name,
        attrs=dict(event_fields) if event_fields else None,
    )


def context(**values: Any) -> Any:
    """Attach ``values`` to every event recorded inside this block (or for the rest of the request)."""
    return pghistory.context(**values)


def events_for(obj: models.Model, *, former_pks: Iterable[Any] = ()) -> models.QuerySet:
    """The recorded changes to ``obj``, newest first.

    ``former_pks`` adds the changes of records of the same model that were merged into ``obj`` and no longer exist
    (D-0030), so both histories read as one.

    Each row has ``pgh_created_at``, ``pgh_label`` (insert, update or delete), ``pgh_data`` (the record after the
    change), ``pgh_diff`` (changed fields, old and new) and ``pgh_context`` (who and where, for example ``user`` and
    ``url``).
    """
    from pghistory.models import Events

    model = type(obj)
    return Events.objects.tracks([obj, *(model(pk=pk) for pk in former_pks)]).order_by("-pgh_created_at", "-pgh_id")


def is_event_model(model: type[models.Model]) -> bool:
    """Whether ``model`` is a change-history event table (code that walks relations must leave these alone)."""
    import pghistory.models

    return issubclass(model, pghistory.models.Event)


def log_action(obj: models.Model, action: str, *, user: Any = None, data: dict | None = None) -> Any:
    """Write an entry in Wagtail's audit log: ``action`` is a registered Wagtail action such as ``wagtail.edit``."""
    from wagtail.log_actions import log

    return log(instance=obj, action=action, user=user, data=data or {})


def record_access(user: Any, action: str, *, obj: models.Model | None = None, target: str = "") -> Any:
    """Note that ``user`` did ``action`` (``view``, ``export``, ``download``...) on ``obj`` or a named ``target``.

    ``target`` is a short label such as a report key, never personal data (D-0099).
    """
    from django.contrib.contenttypes.models import ContentType

    from open_ams.history.models import AccessRecord

    return AccessRecord.objects.create(
        user=user if user is not None and user.is_authenticated else None,
        action=action,
        content_type=ContentType.objects.get_for_model(obj) if obj is not None else None,
        object_id=str(obj.pk) if obj is not None else "",
        target=target,
    )
