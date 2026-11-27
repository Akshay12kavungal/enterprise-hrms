from decimal import Decimal
from django.conf import settings
from django.db import models


class StatutoryRuleConfig(models.Model):
    RULE_TYPES = [
        ("EPF", "Employees Provident Fund (EPF)"),
        ("ESI", "Employee State Insurance (ESI)"),
        ("PROFESSIONAL_TAX", "Professional Tax (PT)"),
        ("TDS_NEW_REGIME", "TDS Income Tax - New Regime"),
        ("TDS_OLD_REGIME", "TDS Income Tax - Old Regime"),
        ("GRATUITY", "Gratuity"),
    ]

    name = models.CharField(max_length=150)
    rule_type = models.CharField(max_length=30, choices=RULE_TYPES, db_index=True)
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True)
    config = models.JSONField(default=dict)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["rule_type", "-effective_from"]

    def __str__(self):
        return f"{self.rule_type}: {self.name} (from {self.effective_from})"


class SalaryStructure(models.Model):
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=30, unique=True)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class SalaryComponent(models.Model):
    COMPONENT_TYPES = [
        ("EARNING", "Earning"),
        ("DEDUCTION", "Deduction"),
    ]
    CALC_TYPES = [
        ("FIXED", "Fixed Monthly Amount"),
        ("PERCENT_OF_CTC", "Percentage of Annual/Monthly CTC"),
        ("PERCENT_OF_BASIC", "Percentage of Basic Salary"),
    ]

    structure = models.ForeignKey(
        SalaryStructure, on_delete=models.CASCADE, related_name="components"
    )
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=30)
    component_type = models.CharField(max_length=15, choices=COMPONENT_TYPES, default="EARNING")
    calculation_type = models.CharField(max_length=25, choices=CALC_TYPES, default="FIXED")
    value = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    is_taxable = models.BooleanField(default=True)
    is_prorated = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["display_order", "id"]
        constraints = [
            models.UniqueConstraint(fields=["structure", "code"], name="uniq_structure_component_code")
        ]

    def __str__(self):
        return f"{self.structure.code} - {self.name}"


class EmployeeSalary(models.Model):
    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.CASCADE, related_name="salary_revisions"
    )
    structure = models.ForeignKey(
        SalaryStructure, on_delete=models.PROTECT, related_name="employee_salaries"
    )
    annual_ctc = models.DecimalField(max_digits=14, decimal_places=2)
    monthly_gross = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    effective_from = models.DateField(db_index=True)
    effective_to = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    component_overrides = models.JSONField(default=dict, blank=True)
    epf_applicable = models.BooleanField(default=True)
    esi_applicable = models.BooleanField(default=True)
    pt_applicable = models.BooleanField(default=True)
    revision_reason = models.CharField(max_length=255, blank=True, default="")
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_from", "-created_at"]

    def __str__(self):
        return f"{self.employee.employee_id} - CTC {self.annual_ctc} (from {self.effective_from})"


class SalaryAdjustment(models.Model):
    TYPES = [
        ("ARREAR", "Salary Arrear"),
        ("REIMBURSEMENT", "Reimbursement"),
        ("BONUS", "Bonus / Incentive"),
        ("DEDUCTION", "Other Deduction"),
    ]
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("APPROVED", "Approved"),
        ("APPLIED", "Applied"),
        ("REJECTED", "Rejected"),
    ]

    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.CASCADE, related_name="salary_adjustments"
    )
    adjustment_type = models.CharField(max_length=20, choices=TYPES)
    title = models.CharField(max_length=150)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payroll_month = models.PositiveSmallIntegerField()
    payroll_year = models.PositiveSmallIntegerField()
    is_taxable = models.BooleanField(default=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")
    notes = models.TextField(blank=True, default="")
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-payroll_year", "-payroll_month", "-created_at"]


class PayrollRun(models.Model):
    STATUS_CHOICES = [
        ("DRAFT", "Draft"),
        ("PROCESSED", "Processed"),
        ("APPROVED", "Approved"),
        ("LOCKED", "Locked"),
    ]

    month = models.PositiveSmallIntegerField()
    year = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=120, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="DRAFT", db_index=True)
    total_gross = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal("0.00"))
    total_deductions = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal("0.00"))
    total_net = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal("0.00"))
    employee_count = models.PositiveIntegerField(default=0)
    processed_at = models.DateTimeField(null=True, blank=True)
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="processed_payrolls"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="approved_payrolls"
    )
    locked_at = models.DateTimeField(null=True, blank=True)
    locked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="locked_payrolls"
    )
    reopened_at = models.DateTimeField(null=True, blank=True)
    reopened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reopened_payrolls"
    )
    reopen_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-year", "-month"]
        constraints = [
            models.UniqueConstraint(fields=["month", "year"], name="uniq_payroll_run_month_year"),
            models.CheckConstraint(condition=models.Q(month__gte=1, month__lte=12), name="chk_payroll_month_range"),
        ]

    def save(self, *args, **kwargs):
        if not self.title:
            self.title = f"Payroll {self.year}-{self.month:02d}"
        super().save(*args, **kwargs)


class PayrollItem(models.Model):
    payroll_run = models.ForeignKey(
        PayrollRun, on_delete=models.CASCADE, related_name="items"
    )
    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.PROTECT, related_name="payroll_items"
    )
    employee_salary = models.ForeignKey(
        EmployeeSalary, on_delete=models.SET_NULL, null=True, blank=True
    )
    total_days = models.PositiveSmallIntegerField(default=30)
    payable_days = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("30.00"))
    lop_days = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))

    earnings_breakdown = models.JSONField(default=dict)
    deductions_breakdown = models.JSONField(default=dict)
    employer_contributions = models.JSONField(default=dict)
    calculation_trace = models.JSONField(default=dict)

    gross_earnings = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    arrears_and_reimbursements = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    epf_employee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    epf_employer = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    esi_employee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    esi_employer = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    professional_tax = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    tds = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    gratuity_accrual = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    lop_deduction = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    other_deductions = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    total_deductions = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    net_pay = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        ordering = ["employee__employee_id"]
        constraints = [
            models.UniqueConstraint(fields=["payroll_run", "employee"], name="uniq_payroll_item_run_emp")
        ]


class Payslip(models.Model):
    payroll_item = models.OneToOneField(
        PayrollItem, on_delete=models.CASCADE, related_name="payslip"
    )
    employee = models.ForeignKey(
        "employees.Employee", on_delete=models.CASCADE, related_name="payslips"
    )
    month = models.PositiveSmallIntegerField()
    year = models.PositiveSmallIntegerField()
    payslip_number = models.CharField(max_length=50, unique=True)
    is_published = models.BooleanField(default=False, db_index=True)
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-year", "-month", "employee__employee_id"]
