from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from apps.ai.models import KnowledgeDocument
from apps.ai.services.rag import ingest_knowledge_document

SAMPLE_POLICIES = [
    {
        "title": "Work From Home Policy",
        "category": "ATTENDANCE_POLICY",
        "version": "1.0",
        "file_name": "wfh_policy.txt",
        "description": "Hybrid work and remote work eligibility, expectations, and approval process.",
        "content": (
            "# Work From Home (WFH) Policy\n\n"
            "## Eligibility\n"
            "Full-time employees who have completed onboarding are eligible for hybrid work. "
            "Employees may work from home up to 2 days per week with prior approval from their reporting manager.\n\n"
            "## Core Working Hours & Availability\n"
            "While working remotely, employees must remain reachable on official chat and email during core hours "
            "(10:00 AM to 4:00 PM local time) and record their attendance check-in and check-out with status WFH.\n\n"
            "## Extended Remote Work\n"
            "Requests for more than 2 consecutive WFH days or temporary relocation require written approval from "
            "both the reporting manager and HR Admin at least 5 working days in advance.\n"
        ),
    },
    {
        "title": "Leave & Attendance Policy",
        "category": "LEAVE_POLICY",
        "version": "1.0",
        "file_name": "leave_attendance_policy.txt",
        "description": "Overview of leave types, carry-forward rules, attendance, and late check-ins.",
        "content": (
            "# Leave & Attendance Policy\n\n"
            "## Leave Types\n"
            "Employees are entitled to Casual Leave (CL), Sick Leave (SL), and Earned Leave (EL) based on company "
            "policy allocations. Leave requests must be submitted through the HRMS and approved by the reporting manager.\n\n"
            "## Sick Leave\n"
            "Sick leave of more than 2 consecutive working days may require a valid medical certificate.\n\n"
            "## Attendance & Late Check-ins\n"
            "Standard working hours follow the employee's assigned shift. Repeated late check-ins or missing "
            "attendance records should be regularized before the monthly payroll cutoff.\n"
        ),
    },
    {
        "title": "Employee Handbook & Notice Period",
        "category": "HANDBOOK",
        "version": "1.0",
        "file_name": "employee_handbook.txt",
        "description": "General workplace guidelines, probation period, notice period, and code of conduct.",
        "content": (
            "# Employee Handbook\n\n"
            "## Probation Period\n"
            "New full-time hires typically serve a 3-month probation period. Confirmation depends on manager review "
            "and satisfactory performance.\n\n"
            "## Notice Period\n"
            "The standard notice period for confirmed full-time employees is as specified in their employment profile "
            "(typically 30 to 60 days). Early release or notice buyout requires approval from the manager and HR.\n\n"
            "## Code of Conduct\n"
            "Employees are expected to maintain professionalism, protect confidential company and customer data, "
            "and follow all information security and workplace respect guidelines.\n"
        ),
    },
]


class Command(BaseCommand):
    help = "Seed and index sample HR policy documents for the AI Assistant RAG knowledge base."

    def handle(self, *args, **options):
        created_count = 0
        for item in SAMPLE_POLICIES:
            doc, created = KnowledgeDocument.objects.get_or_create(
                title=item["title"],
                version=item["version"],
                defaults={
                    "category": item["category"],
                    "description": item["description"],
                    "file": ContentFile(item["content"].encode("utf-8"), name=item["file_name"]),
                    "file_name": item["file_name"],
                    "file_type": "TXT",
                    "file_size": len(item["content"].encode("utf-8")),
                    "access_roles": [],
                    "is_active": True,
                },
            )
            if created or doc.status != "READY":
                ingest_knowledge_document(doc.id)
                doc.refresh_from_db()
                status_label = "created & indexed" if created else "re-indexed"
                created_count += 1 if created else 0
                self.stdout.write(
                    self.style.SUCCESS(
                        f"{status_label}: {doc.title} v{doc.version} ({doc.chunk_count} chunks, {doc.status})"
                    )
                )
            else:
                self.stdout.write(f"already ready: {doc.title} v{doc.version} ({doc.chunk_count} chunks)")
        self.stdout.write(self.style.SUCCESS(f"Done. {created_count} new policy document(s) seeded."))
