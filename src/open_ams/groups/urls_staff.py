# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the groups module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.groups import staff_edit, views

app_name = "open_ams_groups"
urlpatterns = [
    path("", views.GroupListView.as_view(), name="list"),
    path("results/", views.GroupListView.as_view(results_only=True), name="list_results"),
    path("add/", staff_edit.GroupEditView.as_view(), name="add"),
    path("<int:pk>/", views.GroupPageView.as_view(), name="group"),
    path("<int:pk>/edit/", staff_edit.GroupEditView.as_view(), name="edit"),
    path("<int:pk>/members/add/", staff_edit.MemberSearchView.as_view(), name="member_search"),
    path("<int:pk>/members/add/<int:person>/", staff_edit.MemberAddView.as_view(), name="member_add"),
    path("<int:pk>/members/<int:person>/leave/", staff_edit.LeaveView.as_view(), name="leave"),
    path("people/<int:person>/add/", staff_edit.MemberAddView.as_view(), name="person_add"),
    path("terms/<int:pk>/", staff_edit.TermEditView.as_view(), name="term_edit"),
    path("terms/<int:pk>/end/", staff_edit.TermEndView.as_view(), name="term_end"),
]
