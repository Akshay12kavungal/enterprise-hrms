from rest_framework import serializers
from .models import ChatMessage, Conversation, KnowledgeDocument, MessageFeedback


class ChatMessageSerializer(serializers.ModelSerializer):
    user_feedback = serializers.SerializerMethodField()

    class Meta:
        model = ChatMessage
        fields = [
            "id",
            "role",
            "content",
            "intent",
            "sources",
            "tool_calls",
            "chart_data",
            "pending_action",
            "action_status",
            "latency_ms",
            "is_error",
            "user_feedback",
            "created_at",
        ]
        read_only_fields = fields

    def get_user_feedback(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        fb = obj.feedback.filter(user=request.user).first()
        return fb.rating if fb else None


class ConversationListSerializer(serializers.ModelSerializer):
    message_count = serializers.IntegerField(source="messages.count", read_only=True)

    class Meta:
        model = Conversation
        fields = ["id", "title", "message_count", "is_archived", "created_at", "updated_at"]
        read_only_fields = ["id", "message_count", "created_at", "updated_at"]


class ConversationDetailSerializer(serializers.ModelSerializer):
    messages = ChatMessageSerializer(many=True, read_only=True)

    class Meta:
        model = Conversation
        fields = ["id", "title", "summary", "messages", "created_at", "updated_at"]
        read_only_fields = fields


class ChatRequestSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=4000, trim_whitespace=True)
    conversation_id = serializers.UUIDField(required=False, allow_null=True)
    stream = serializers.BooleanField(required=False, default=False)


class ConfirmActionSerializer(serializers.Serializer):
    message_id = serializers.UUIDField()
    decision = serializers.ChoiceField(choices=["CONFIRM", "CANCEL"])


class KnowledgeDocumentSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(source="uploaded_by.full_name", read_only=True, default="")
    department_name = serializers.CharField(source="department.name", read_only=True, default="")

    class Meta:
        model = KnowledgeDocument
        fields = [
            "id",
            "title",
            "description",
            "category",
            "file",
            "file_name",
            "file_type",
            "file_size",
            "version",
            "access_roles",
            "department",
            "department_name",
            "status",
            "error_message",
            "chunk_count",
            "is_active",
            "uploaded_by_name",
            "processed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "file_name",
            "file_type",
            "file_size",
            "status",
            "error_message",
            "chunk_count",
            "uploaded_by_name",
            "processed_at",
            "created_at",
            "updated_at",
        ]


class KnowledgeDocumentUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model = KnowledgeDocument
        fields = [
            "title",
            "description",
            "category",
            "file",
            "version",
            "access_roles",
            "department",
        ]

    def validate_file(self, value):
        name = (value.name or "").lower()
        if not name.endswith((".pdf", ".docx", ".txt")):
            raise serializers.ValidationError("Only PDF, DOCX, and TXT files are supported.")
        if value.size > 20 * 1024 * 1024:
            raise serializers.ValidationError("File size must not exceed 20 MB.")
        import os
        from config.security import validate_file_signature

        _, ext = os.path.splitext(name)
        valid_sig, sig_err = validate_file_signature(value, ext)
        if not valid_sig:
            raise serializers.ValidationError(sig_err)
        return value


class MessageFeedbackSerializer(serializers.ModelSerializer):
    message_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = MessageFeedback
        fields = ["id", "message_id", "rating", "comment", "created_at"]
        read_only_fields = ["id", "created_at"]
