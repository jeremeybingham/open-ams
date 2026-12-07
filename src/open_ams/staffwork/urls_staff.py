# SPDX-License-Identifier: AGPL-3.0-or-later
"""Staff URLs of the staffwork module, mounted inside the Wagtail admin by ``wagtail_hooks.py``."""

from django.urls import path

from open_ams.staffwork import views

app_name = "open_ams_staffwork"
urlpatterns = [
    path("tasks/", views.TaskListView.as_view(), name="tasks"),
    path("tasks/add/", views.TaskAddView.as_view(), name="task_add"),
    path("tasks/<int:pk>/", views.TaskPageView.as_view(), name="task"),
    path("tasks/<int:pk>/edit/", views.TaskEditView.as_view(), name="task_edit"),
    path("tasks/<int:pk>/delete/", views.TaskDeleteView.as_view(), name="task_delete"),
    path("tasks/<int:pk>/done/", views.TaskStateView.as_view(done=True), name="task_done"),
    path("tasks/<int:pk>/reopen/", views.TaskStateView.as_view(done=False), name="task_reopen"),
    path("notes/add/<str:kind>/<int:pk>/", views.NoteAddView.as_view(), name="note_add"),
    path("notes/<int:pk>/edit/", views.NoteEditView.as_view(), name="note_edit"),
    path("notes/<int:pk>/delete/", views.NoteDeleteView.as_view(), name="note_delete"),
    path("notes/<int:pk>/pin/", views.NotePinView.as_view(), name="note_pin"),
    path("find/", views.SearchView.as_view(), name="search"),
]
