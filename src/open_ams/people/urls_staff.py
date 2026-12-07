# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the people module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.people import duplicate_views, organization_views, staff_edit, views

app_name = "open_ams_people"
urlpatterns = [
    path("", views.PeopleListView.as_view(), name="list"),
    path("results/", views.PeopleListView.as_view(results_only=True), name="list_results"),
    path("add/", staff_edit.PersonAddView.as_view(), name="add"),
    path("duplicates/", duplicate_views.DuplicateListView.as_view(), name="duplicates"),
    path("merge/<int:a>/<int:b>/", duplicate_views.MergeView.as_view(), name="merge"),
    path("<int:pk>/merge/", duplicate_views.MergeWithView.as_view(), name="merge_with"),
    path("<int:pk>/", views.MemberPageView.as_view(), name="member"),
    path("<int:pk>/edit/", staff_edit.PersonEditView.as_view(), name="edit"),
    path("<int:person_pk>/relationships/add/", staff_edit.RelationshipAddView.as_view(), name="relationship_add"),
    path("relationships/<int:pk>/end/", staff_edit.RelationshipEndView.as_view(), name="relationship_end"),
    path("contacts/<str:owner>/<int:owner_pk>/<str:kind>/add/", staff_edit.ContactView.as_view(), name="contact_add"),
    path("contacts/<str:kind>/<int:pk>/", staff_edit.ContactView.as_view(), name="contact"),
    path("contacts/<str:kind>/<int:pk>/remove/", staff_edit.ContactRemoveView.as_view(), name="contact_remove"),
    path("organizations/", organization_views.OrganizationListView.as_view(), name="organizations"),
    path(
        "organizations/results/",
        organization_views.OrganizationListView.as_view(results_only=True),
        name="organizations_results",
    ),
    path("organizations/add/", staff_edit.OrganizationAddView.as_view(), name="organization_add"),
    path("organizations/<int:pk>/", organization_views.OrganizationPageView.as_view(), name="organization"),
    path("organizations/<int:pk>/edit/", staff_edit.OrganizationEditView.as_view(), name="organization_edit"),
    path(
        "organizations/<int:organization_pk>/people/add/",
        staff_edit.OrganizationPersonSearchView.as_view(),
        name="organization_person_search",
    ),
    path(
        "organizations/<int:organization_pk>/people/add/<int:person_pk>/",
        staff_edit.OrganizationPersonAddView.as_view(),
        name="organization_person_add",
    ),
]
