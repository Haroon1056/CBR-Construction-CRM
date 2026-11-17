from django.urls import path
from . import views, attachments_views, import_views

from . import bulk_views

from . import property_photo_views

urlpatterns = [
    path('<uuid:lead_id>/property-photo/', property_photo_views.lead_property_photo, name='lead-property-photo'),
    path('<uuid:lead_id>/property-photo/thumbnail/', property_photo_views.lead_property_thumbnail, name='lead-property-thumbnail'),
    path("bulk/", bulk_views.lead_bulk, name="leads-bulk"),
    path("", views.leads_collection, name="leads-collection"),
    path("assignees/", views.lead_assignees, name="leads-assignees"),
    path("duplicates/", views.lead_duplicates, name="leads-duplicates"),
    path("export/", views.lead_export, name="leads-export"),
    path("<uuid:lead_id>/", views.lead_detail, name="leads-detail"),
    path("<uuid:lead_id>/archive/", views.lead_archive, name="leads-archive"),
    path("<uuid:lead_id>/notes/", views.lead_notes, name="leads-notes"),
    path("<uuid:lead_id>/tasks/", views.lead_tasks, name="leads-tasks"),
    path("<uuid:lead_id>/tasks/<uuid:task_id>/", views.lead_task_detail, name="leads-task-detail"),
    path("<uuid:lead_id>/activity/", views.lead_activities, name="leads-activity"),

    path("<uuid:lead_id>/attachments/", attachments_views.lead_attachments, name="lead-attachments"),
    path("<uuid:lead_id>/attachments/<uuid:attachment_id>/", attachments_views.lead_attachment_delete, name="lead-attachment-delete"),
    path("<uuid:lead_id>/attachments/<uuid:attachment_id>/download/", attachments_views.lead_attachment_download, name="lead-attachment-download"),

    path(
        "import/preview/",
        import_views.preview_csv,
        name="leads-import-preview",
    ),
    path(
        "import/commit/",
        import_views.commit_csv,
        name="leads-import-commit",
    ),
]
