# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the mocked bill run (prototype, #22), mounted inside the Wagtail admin."""

from django.urls import path

from open_ams.billing import prototype

app_name = "open_ams_billing"
urlpatterns = [
    path("bill-run-prototype/", prototype.StartView.as_view(), name="start"),
    path("bill-run-prototype/draft/", prototype.DraftView.as_view(), name="draft"),
    path("bill-run-prototype/progress/", prototype.ProgressView.as_view(), name="progress"),
]
