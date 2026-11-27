from django.contrib import admin
from .models import (
    EmergencyContact,
    Employee,
    EmployeeDocument,
    EmployeeSensitiveProfile,
    EmploymentHistory,
    HRRequest,
)

admin.site.register(Employee)
admin.site.register(EmployeeSensitiveProfile)
admin.site.register(EmergencyContact)
admin.site.register(EmployeeDocument)
admin.site.register(EmploymentHistory)
admin.site.register(HRRequest)
