from django.contrib import admin
from .models import ChatMessage, Conversation, DocumentChunk, KnowledgeDocument, MessageFeedback


@admin.register(KnowledgeDocument)
class KnowledgeDocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "file_type", "version", "status", "chunk_count", "is_active", "created_at")
    list_filter = ("category", "file_type", "status", "is_active")
    search_fields = ("title", "file_name", "description")


@admin.register(DocumentChunk)
class DocumentChunkAdmin(admin.ModelAdmin):
    list_display = ("document", "chunk_index", "section_title", "page_number", "token_count")
    list_filter = ("document",)


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "is_archived", "updated_at")
    search_fields = ("title", "user__email")


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ("conversation", "role", "intent", "action_status", "latency_ms", "created_at")
    list_filter = ("role", "intent", "action_status", "is_error")


@admin.register(MessageFeedback)
class MessageFeedbackAdmin(admin.ModelAdmin):
    list_display = ("message", "user", "rating", "created_at")
    list_filter = ("rating",)
