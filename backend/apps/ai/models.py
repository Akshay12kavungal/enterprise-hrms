import uuid
from django.conf import settings
from django.db import models


class KnowledgeDocument(models.Model):
    CATEGORY_CHOICES = [
        ("HR_POLICY", "HR Policy"),
        ("HANDBOOK", "Employee Handbook"),
        ("LEAVE_POLICY", "Leave Policy"),
        ("ATTENDANCE_POLICY", "Attendance Policy"),
        ("PAYROLL_POLICY", "Payroll Policy"),
        ("CODE_OF_CONDUCT", "Code of Conduct"),
        ("CONTRACT", "Employment Contract Template"),
        ("OTHER", "Other"),
    ]
    FILE_TYPE_CHOICES = [
        ("PDF", "PDF"),
        ("DOCX", "DOCX"),
        ("TXT", "TXT"),
    ]
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("PROCESSING", "Processing"),
        ("READY", "Ready"),
        ("FAILED", "Failed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES, default="HR_POLICY", db_index=True)
    file = models.FileField(upload_to="ai_knowledge/%Y/%m/")
    file_name = models.CharField(max_length=255, blank=True, default="")
    file_type = models.CharField(max_length=10, choices=FILE_TYPE_CHOICES)
    file_size = models.PositiveIntegerField(default=0)
    version = models.CharField(max_length=32, default="1.0")

    # RBAC scoping: empty list = visible to all authenticated users
    access_roles = models.JSONField(
        default=list,
        blank=True,
        help_text="Allowed Role codes (empty = all authenticated users).",
    )
    department = models.ForeignKey(
        "organization.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_knowledge_documents",
        help_text="Optional department restriction.",
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING", db_index=True)
    error_message = models.TextField(blank=True, default="")
    chunk_count = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_knowledge_documents",
    )
    processed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["category", "is_active", "status"]),
        ]

    def __str__(self):
        return f"{self.title} v{self.version} [{self.status}]"


class DocumentChunk(models.Model):
    document = models.ForeignKey(
        KnowledgeDocument, on_delete=models.CASCADE, related_name="chunks"
    )
    chunk_index = models.PositiveIntegerField()
    content = models.TextField()
    section_title = models.CharField(max_length=255, blank=True, default="")
    page_number = models.PositiveIntegerField(null=True, blank=True)
    token_count = models.PositiveIntegerField(default=0)
    # Portable embedding vector stored as JSON float array.
    # On PostgreSQL with pgvector enabled, retrieval casts to vector for cosine distance.
    embedding = models.JSONField(default=list, blank=True)
    embedding_model = models.CharField(max_length=120, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["document", "chunk_index"]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "chunk_index"], name="uniq_ai_doc_chunk_index"
            ),
        ]

    def __str__(self):
        return f"{self.document.title} [chunk {self.chunk_index}]"


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_conversations",
        db_index=True,
    )
    title = models.CharField(max_length=200, default="New Conversation")
    summary = models.TextField(blank=True, default="")
    summary_message_count = models.PositiveIntegerField(default=0)
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["user", "-updated_at"]),
        ]

    def __str__(self):
        return f"{self.user.email}: {self.title}"


class ChatMessage(models.Model):
    ROLE_CHOICES = [
        ("USER", "User"),
        ("ASSISTANT", "Assistant"),
        ("SYSTEM", "System"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    role = models.CharField(max_length=15, choices=ROLE_CHOICES, db_index=True)
    content = models.TextField()
    intent = models.CharField(max_length=64, blank=True, default="")
    sources = models.JSONField(default=list, blank=True)
    tool_calls = models.JSONField(default=list, blank=True)
    chart_data = models.JSONField(null=True, blank=True)
    pending_action = models.JSONField(null=True, blank=True)
    action_status = models.CharField(
        max_length=20,
        choices=[
            ("NONE", "None"),
            ("PENDING", "Pending Confirmation"),
            ("CONFIRMED", "Confirmed"),
            ("CANCELLED", "Cancelled"),
        ],
        default="NONE",
    )
    token_usage = models.JSONField(default=dict, blank=True)
    latency_ms = models.PositiveIntegerField(default=0)
    is_error = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["conversation", "created_at"]),
        ]

    def __str__(self):
        return f"[{self.role}] {self.content[:50]}"


class MessageFeedback(models.Model):
    RATING_CHOICES = [
        ("UP", "Helpful"),
        ("DOWN", "Not Helpful"),
    ]

    message = models.ForeignKey(
        ChatMessage, on_delete=models.CASCADE, related_name="feedback"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ai_feedback"
    )
    rating = models.CharField(max_length=10, choices=RATING_CHOICES)
    comment = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["message", "user"], name="uniq_ai_message_user_feedback"
            ),
        ]

    def __str__(self):
        return f"{self.rating} on {self.message_id} by {self.user.email}"
