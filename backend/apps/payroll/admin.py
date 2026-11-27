from django.contrib import admin
from .models import (
    EmployeeSalary,
    PayrollItem,
    PayrollRun,
    Payslip,
    SalaryAdjustment,
    SalaryComponent,
    SalaryStructure,
    StatutoryRuleConfig,
)

admin.site.register(StatutoryRuleConfig)
admin.site.register(SalaryStructure)
admin.site.register(SalaryComponent)
admin.site.register(EmployeeSalary)
admin.site.register(SalaryAdjustment)
admin.site.register(PayrollRun)
admin.site.register(PayrollItem)
admin.site.register(Payslip)
