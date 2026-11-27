from django.contrib import admin
from .models import AttendanceCorrectionRequest, AttendanceRecord, WFHRequest

admin.site.register(AttendanceRecord)
admin.site.register(AttendanceCorrectionRequest)
admin.site.register(WFHRequest)
