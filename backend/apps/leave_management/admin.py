from django.contrib import admin
from .models import LeaveAuditLog, LeaveBalance, LeavePolicy, LeaveRequest, LeaveType

admin.site.register(LeaveType)
admin.site.register(LeavePolicy)
admin.site.register(LeaveBalance)
admin.site.register(LeaveRequest)
admin.site.register(LeaveAuditLog)
