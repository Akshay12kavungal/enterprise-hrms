import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.attendance.models import AttendanceRecord
from apps.audit.services import log_audit_event
from apps.employees.models import Employee, EmployeeSensitiveProfile
from apps.leave_management.models import LeaveRequest
from .models import (
    EmployeeSalary,
    PayrollItem,
    PayrollRun,
    Payslip,
    SalaryAdjustment,
    StatutoryRuleConfig,
)


def _q(val) -> Decimal:
    return Decimal(str(val or "0")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def get_effective_statutory_rule(rule_type: str, target_date: date) -> StatutoryRuleConfig | None:
    return (
        StatutoryRuleConfig.objects.filter(
            rule_type=rule_type,
            is_active=True,
            effective_from__lte=target_date,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=target_date))
        .order_by("-effective_from")
        .first()
    )


def compute_component_amounts(emp_salary: EmployeeSalary) -> tuple[dict, dict]:
    monthly_ctc = _q(emp_salary.annual_ctc / Decimal("12"))
    components = list(emp_salary.structure.components.all())
    overrides = emp_salary.component_overrides or {}

    earnings = {}
    deductions = {}
    basic_amount = Decimal("0.00")

    # First pass: compute BASIC (or fixed/CTC percent components)
    for comp in components:
        if comp.code in overrides:
            amount = _q(overrides[comp.code])
        elif comp.calculation_type == "FIXED":
            amount = _q(comp.value)
        elif comp.calculation_type == "PERCENT_OF_CTC":
            amount = _q(monthly_ctc * (comp.value / Decimal("100")))
        else:
            amount = Decimal("0.00")

        if comp.code == "BASIC":
            basic_amount = amount
        if comp.component_type == "EARNING":
            earnings[comp.code] = {"name": comp.name, "amount": amount, "is_prorated": comp.is_prorated, "is_taxable": comp.is_taxable}
        else:
            deductions[comp.code] = {"name": comp.name, "amount": amount, "is_prorated": comp.is_prorated}

    # Second pass: PERCENT_OF_BASIC
    for comp in components:
        if comp.calculation_type == "PERCENT_OF_BASIC" and comp.code not in overrides:
            amount = _q(basic_amount * (comp.value / Decimal("100")))
            if comp.component_type == "EARNING":
                earnings[comp.code]["amount"] = amount
            else:
                deductions[comp.code]["amount"] = amount

    return earnings, deductions


def compute_lop_days(employee: Employee, month: int, year: int) -> Decimal:
    _, num_days = calendar.monthrange(year, month)
    period_start = date(year, month, 1)
    period_end = date(year, month, num_days)

    lop_days = Decimal("0.00")

    # Approved unpaid leaves overlapping this month
    unpaid_leaves = LeaveRequest.objects.select_related("leave_type").filter(
        employee=employee,
        status="APPROVED",
        leave_type__is_paid=False,
        start_date__lte=period_end,
        end_date__gte=period_start,
    )
    for req in unpaid_leaves:
        if req.is_half_day:
            lop_days += Decimal("0.50")
        else:
            overlap_start = max(req.start_date, period_start)
            overlap_end = min(req.end_date, period_end)
            curr = overlap_start
            while curr <= overlap_end:
                lop_days += Decimal("1.00")
                curr += timedelta(days=1)

    # Attendance records marked ABSENT (excluding dates already counted on unpaid leave)
    absent_count = AttendanceRecord.objects.filter(
        employee=employee,
        date__gte=period_start,
        date__lte=period_end,
        status="ABSENT",
    ).count()
    half_day_count = AttendanceRecord.objects.filter(
        employee=employee,
        date__gte=period_start,
        date__lte=period_end,
        status="HALF_DAY",
    ).count()

    # Use max to avoid double-counting unpaid leave & absent on same day if synced
    attendance_lop = Decimal(str(absent_count)) + (Decimal(str(half_day_count)) * Decimal("0.50"))
    return min(Decimal(str(num_days)), max(lop_days, attendance_lop))


def calculate_statutory_deductions(
    *,
    basic_pay: Decimal,
    gross_pay: Decimal,
    taxable_monthly_income: Decimal,
    emp_salary: EmployeeSalary,
    tax_regime: str,
    period_end: date,
) -> dict:
    trace = {}
    epf_emp = Decimal("0.00")
    epf_er = Decimal("0.00")
    esi_emp = Decimal("0.00")
    esi_er = Decimal("0.00")
    pt = Decimal("0.00")
    tds = Decimal("0.00")
    gratuity = Decimal("0.00")

    # 1. EPF
    if emp_salary.epf_applicable:
        epf_rule = get_effective_statutory_rule("EPF", period_end)
        if epf_rule:
            cfg = epf_rule.config
            ceiling = _q(cfg.get("wage_ceiling", 0))
            restrict = bool(cfg.get("restrict_to_ceiling", True))
            epf_wage = min(basic_pay, ceiling) if (restrict and ceiling > 0) else basic_pay
            epf_emp = _q(epf_wage * Decimal(str(cfg.get("employee_rate", "0"))))
            epf_er = _q(epf_wage * Decimal(str(cfg.get("employer_rate", "0"))))
            trace["epf_rule"] = epf_rule.name

    # 2. ESI
    if emp_salary.esi_applicable:
        esi_rule = get_effective_statutory_rule("ESI", period_end)
        if esi_rule:
            cfg = esi_rule.config
            gross_ceiling = _q(cfg.get("gross_ceiling", 0))
            if gross_ceiling == 0 or gross_pay <= gross_ceiling:
                esi_emp = _q(gross_pay * Decimal(str(cfg.get("employee_rate", "0"))))
                esi_er = _q(gross_pay * Decimal(str(cfg.get("employer_rate", "0"))))
                trace["esi_rule"] = esi_rule.name

    # 3. Professional Tax (slab lookup)
    if emp_salary.pt_applicable:
        pt_rule = get_effective_statutory_rule("PROFESSIONAL_TAX", period_end)
        if pt_rule:
            for slab in pt_rule.config.get("slabs", []):
                min_val = _q(slab.get("min", 0))
                max_val = slab.get("max")
                if gross_pay >= min_val and (max_val is None or gross_pay <= _q(max_val)):
                    pt = _q(slab.get("tax", 0))
                    break
            trace["pt_rule"] = pt_rule.name

    # 4. TDS (annualized projection using effective regime slabs)
    tds_rule_type = "TDS_OLD_REGIME" if tax_regime == "OLD" else "TDS_NEW_REGIME"
    tds_rule = get_effective_statutory_rule(tds_rule_type, period_end)
    if tds_rule:
        cfg = tds_rule.config
        std_ded = _q(cfg.get("standard_deduction", 0))
        cess_rate = Decimal(str(cfg.get("cess_rate", "0")))
        annual_taxable = max(Decimal("0.00"), (taxable_monthly_income * Decimal("12")) - std_ded)
        annual_tax = Decimal("0.00")
        prev_limit = Decimal("0.00")
        for slab in cfg.get("slabs", []):
            upto = slab.get("upto")
            rate = Decimal(str(slab.get("rate", "0")))
            if annual_taxable <= prev_limit:
                break
            if upto is None:
                annual_tax += (annual_taxable - prev_limit) * rate
                break
            upto_dec = _q(upto)
            taxable_slice = min(annual_taxable, upto_dec) - prev_limit
            if taxable_slice > 0:
                annual_tax += taxable_slice * rate
            prev_limit = upto_dec

        rebate_limit = _q(cfg.get("rebate_upto", 0))
        if rebate_limit > 0 and annual_taxable <= rebate_limit:
            annual_tax = Decimal("0.00")

        annual_tax_with_cess = annual_tax * (Decimal("1") + cess_rate)
        tds = _q(annual_tax_with_cess / Decimal("12"))
        trace["tds_rule"] = tds_rule.name

    # 5. Gratuity accrual (employer liability tracking)
    grat_rule = get_effective_statutory_rule("GRATUITY", period_end)
    if grat_rule:
        cfg = grat_rule.config
        num = Decimal(str(cfg.get("rate_numerator", 0)))
        den = Decimal(str(cfg.get("rate_denominator", 26))) or Decimal("26")
        gratuity = _q((basic_pay * num / den) / Decimal("12"))
        trace["gratuity_rule"] = grat_rule.name

    return {
        "epf_employee": epf_emp,
        "epf_employer": epf_er,
        "esi_employee": esi_emp,
        "esi_employer": esi_er,
        "professional_tax": pt,
        "tds": tds,
        "gratuity_accrual": gratuity,
        "trace": trace,
    }


@transaction.atomic
def process_payroll_run(payroll_run: PayrollRun, *, actor=None, request=None) -> PayrollRun:
    if payroll_run.status == "LOCKED":
        raise ValidationError("Locked payroll run cannot be re-processed. Reopen it first.")

    _, num_days = calendar.monthrange(payroll_run.year, payroll_run.month)
    period_end = date(payroll_run.year, payroll_run.month, num_days)

    # Clear previous draft/processed items before recomputing
    payroll_run.items.all().delete()

    active_employees = Employee.objects.filter(
        status__in=["ACTIVE", "PROBATION", "NOTICE_PERIOD"],
        joining_date__lte=period_end,
    ).select_related("department", "designation")

    total_gross_sum = Decimal("0.00")
    total_ded_sum = Decimal("0.00")
    total_net_sum = Decimal("0.00")
    processed_count = 0

    for emp in active_employees:
        emp_salary = (
            EmployeeSalary.objects.select_related("structure")
            .prefetch_related("structure__components")
            .filter(
                employee=emp,
                is_active=True,
                effective_from__lte=period_end,
            )
            .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=date(payroll_run.year, payroll_run.month, 1)))
            .order_by("-effective_from")
            .first()
        )
        if not emp_salary:
            continue

        lop_days = compute_lop_days(emp, payroll_run.month, payroll_run.year)
        payable_days = max(Decimal("0.00"), Decimal(str(num_days)) - lop_days)
        proration_factor = payable_days / Decimal(str(num_days))

        earnings_map, deductions_map = compute_component_amounts(emp_salary)

        prorated_earnings = {}
        full_earnings_total = Decimal("0.00")
        prorated_earnings_total = Decimal("0.00")
        taxable_earnings_total = Decimal("0.00")
        prorated_basic = Decimal("0.00")

        for code, info in earnings_map.items():
            full_amt = info["amount"]
            full_earnings_total += full_amt
            actual_amt = _q(full_amt * proration_factor) if info["is_prorated"] else full_amt
            prorated_earnings[code] = float(actual_amt)
            prorated_earnings_total += actual_amt
            if info["is_taxable"]:
                taxable_earnings_total += actual_amt
            if code == "BASIC":
                prorated_basic = actual_amt

        lop_deduction = max(Decimal("0.00"), _q(full_earnings_total - prorated_earnings_total))

        # Apply approved adjustments (arrears, reimbursements, bonuses, custom deductions)
        adjustments = SalaryAdjustment.objects.filter(
            employee=emp,
            payroll_month=payroll_run.month,
            payroll_year=payroll_run.year,
            status__in=["APPROVED", "APPLIED"],
        )
        adj_earnings = Decimal("0.00")
        adj_taxable = Decimal("0.00")
        adj_deductions = Decimal("0.00")
        for adj in adjustments:
            if adj.adjustment_type == "DEDUCTION":
                adj_deductions += adj.amount
            else:
                adj_earnings += adj.amount
                if adj.is_taxable:
                    adj_taxable += adj.amount
            if adj.status == "APPROVED":
                adj.status = "APPLIED"
                adj.save(update_fields=["status"])

        gross_pay = _q(prorated_earnings_total + adj_earnings)
        sensitive = EmployeeSensitiveProfile.objects.filter(employee=emp).first()
        tax_regime = sensitive.tax_regime if sensitive else "NEW"

        statutory = calculate_statutory_deductions(
            basic_pay=prorated_basic,
            gross_pay=gross_pay,
            taxable_monthly_income=_q(taxable_earnings_total + adj_taxable),
            emp_salary=emp_salary,
            tax_regime=tax_regime,
            period_end=period_end,
        )

        custom_ded_total = sum((d["amount"] for d in deductions_map.values()), Decimal("0.00"))
        other_ded = _q(custom_ded_total + adj_deductions)

        total_deductions = _q(
            statutory["epf_employee"]
            + statutory["esi_employee"]
            + statutory["professional_tax"]
            + statutory["tds"]
            + other_ded
        )
        net_pay = max(Decimal("0.00"), _q(gross_pay - total_deductions))

        ded_breakdown = {
            "epf": float(statutory["epf_employee"]),
            "esi": float(statutory["esi_employee"]),
            "professional_tax": float(statutory["professional_tax"]),
            "tds": float(statutory["tds"]),
            "other": float(other_ded),
            "lop_reduction_note": float(lop_deduction),
        }

        item = PayrollItem.objects.create(
            payroll_run=payroll_run,
            employee=emp,
            employee_salary=emp_salary,
            total_days=num_days,
            payable_days=payable_days,
            lop_days=lop_days,
            earnings_breakdown=prorated_earnings,
            deductions_breakdown=ded_breakdown,
            employer_contributions={
                "epf_employer": float(statutory["epf_employer"]),
                "esi_employer": float(statutory["esi_employer"]),
                "gratuity_accrual": float(statutory["gratuity_accrual"]),
            },
            calculation_trace=statutory["trace"],
            gross_earnings=gross_pay,
            arrears_and_reimbursements=_q(adj_earnings),
            epf_employee=statutory["epf_employee"],
            epf_employer=statutory["epf_employer"],
            esi_employee=statutory["esi_employee"],
            esi_employer=statutory["esi_employer"],
            professional_tax=statutory["professional_tax"],
            tds=statutory["tds"],
            gratuity_accrual=statutory["gratuity_accrual"],
            lop_deduction=lop_deduction,
            other_deductions=other_ded,
            total_deductions=total_deductions,
            net_pay=net_pay,
        )

        Payslip.objects.update_or_create(
            payroll_item=item,
            defaults={
                "employee": emp,
                "month": payroll_run.month,
                "year": payroll_run.year,
                "payslip_number": f"PS-{payroll_run.year}{payroll_run.month:02d}-{emp.employee_id}",
                "is_published": False,
            },
        )

        total_gross_sum += gross_pay
        total_ded_sum += total_deductions
        total_net_sum += net_pay
        processed_count += 1

    payroll_run.status = "PROCESSED"
    payroll_run.total_gross = total_gross_sum
    payroll_run.total_deductions = total_ded_sum
    payroll_run.total_net = total_net_sum
    payroll_run.employee_count = processed_count
    payroll_run.processed_at = timezone.now()
    payroll_run.processed_by = actor if (actor and actor.is_authenticated) else None
    payroll_run.save()

    log_audit_event(
        actor=actor,
        module="payroll",
        action="UPDATE",
        entity_type="PayrollRun",
        entity_id=payroll_run.id,
        description=f"Processed payroll {payroll_run.year}-{payroll_run.month:02d} for {processed_count} employees",
        request=request,
    )
    return payroll_run


@transaction.atomic
def approve_payroll_run(payroll_run: PayrollRun, *, actor, request=None) -> PayrollRun:
    if payroll_run.status != "PROCESSED":
        raise ValidationError("Only processed payroll runs can be approved.")
    payroll_run.status = "APPROVED"
    payroll_run.approved_at = timezone.now()
    payroll_run.approved_by = actor
    payroll_run.save(update_fields=["status", "approved_at", "approved_by"])
    log_audit_event(
        actor=actor,
        module="payroll",
        action="APPROVE",
        entity_type="PayrollRun",
        entity_id=payroll_run.id,
        description=f"Approved payroll {payroll_run.year}-{payroll_run.month:02d}",
        request=request,
    )
    return payroll_run


@transaction.atomic
def lock_payroll_run(payroll_run: PayrollRun, *, actor, request=None) -> PayrollRun:
    if payroll_run.status != "APPROVED":
        raise ValidationError("Only approved payroll runs can be locked.")
    payroll_run.status = "LOCKED"
    payroll_run.locked_at = timezone.now()
    payroll_run.locked_by = actor
    payroll_run.save(update_fields=["status", "locked_at", "locked_by"])
    Payslip.objects.filter(payroll_item__payroll_run=payroll_run).update(is_published=True)
    log_audit_event(
        actor=actor,
        module="payroll",
        action="LOCK",
        entity_type="PayrollRun",
        entity_id=payroll_run.id,
        description=f"Locked payroll {payroll_run.year}-{payroll_run.month:02d} and published payslips",
        request=request,
    )
    return payroll_run


@transaction.atomic
def reopen_payroll_run(payroll_run: PayrollRun, *, actor, reason: str, request=None) -> PayrollRun:
    if payroll_run.status != "LOCKED":
        raise ValidationError("Only locked payroll runs can be reopened.")
    if not reason or not reason.strip():
        raise ValidationError("A detailed reason is required to reopen a locked payroll run.")
    payroll_run.status = "DRAFT"
    payroll_run.reopened_at = timezone.now()
    payroll_run.reopened_by = actor
    payroll_run.reopen_reason = reason
    payroll_run.save(update_fields=["status", "reopened_at", "reopened_by", "reopen_reason"])
    Payslip.objects.filter(payroll_item__payroll_run=payroll_run).update(is_published=False)
    log_audit_event(
        actor=actor,
        module="payroll",
        action="REOPEN",
        entity_type="PayrollRun",
        entity_id=payroll_run.id,
        description=f"Reopened locked payroll {payroll_run.year}-{payroll_run.month:02d}: {reason}",
        request=request,
    )
    return payroll_run
