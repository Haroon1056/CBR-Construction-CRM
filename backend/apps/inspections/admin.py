from django.contrib import admin
from .models import Inspection, InspectionEvent, InspectionPhoto
admin.site.register(Inspection)
admin.site.register(InspectionEvent)
admin.site.register(InspectionPhoto)
