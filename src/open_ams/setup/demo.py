# SPDX-License-Identifier: AGPL-3.0-or-later
"""Demo data for the first-run setup (D-0206): the demo association and its staff login are in place by now, so a
demo install's setup is finished and its setup screen closed."""

from open_ams.demo import Demo, register
from open_ams.setup import service


@register("setup", fills=[])
def build(demo: Demo) -> None:
    service.finish_if_ready()
