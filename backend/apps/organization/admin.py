from django.contrib import admin
from .models import (
    Announcement,
    CompanySettings,
    Department,
    Designation,
    Holiday,
    Shift,
    WorkLocation,
)

admin.site.register(CompanySettings)
admin.site.register(Department)
admin.site.register(Designation)
admin.site.register(WorkLocation)
admin.site.register(Shift)
admin.site.register(Holiday)
admin.site.register(Announcement)
