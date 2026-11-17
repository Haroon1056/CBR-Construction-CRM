from django.urls import path
from . import views, views4b
urlpatterns = [
    path("", views.collection, name="customers-collection"),
    path("convert/", views.convert, name="customers-convert"),
    path("create-full/", views4b.create_full, name="customers-create-full"),
    path("<uuid:customer_id>/", views.detail, name="customers-detail"),
    path("<uuid:customer_id>/properties/", views.properties, name="customers-properties"),
    path("<uuid:customer_id>/notes/", views.notes, name="customers-notes"),
    path("<uuid:customer_id>/properties/<uuid:property_id>/", views.property_detail, name="customers-property-detail"),
    path("<uuid:customer_id>/properties/<uuid:property_id>/photo/", views4b.property_photo, name="customers-property-photo"),
    path("<uuid:customer_id>/properties/<uuid:property_id>/gallery/", views4b.gallery, name="customers-property-gallery"),
    path("<uuid:customer_id>/properties/<uuid:property_id>/gallery/<uuid:photo_id>/", views4b.gallery_image, name="customers-property-gallery-image"),
]
