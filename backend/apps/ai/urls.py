from django.urls import path
from .views import (
    ChatView,
    ConfirmActionView,
    ConversationDetailView,
    ConversationListCreateView,
    KnowledgeDocumentDeleteView,
    KnowledgeDocumentListView,
    KnowledgeDocumentUploadView,
    MessageFeedbackView,
)

urlpatterns = [
    path("chat/", ChatView.as_view(), name="ai-chat"),
    path("actions/confirm/", ConfirmActionView.as_view(), name="ai-action-confirm"),
    path("conversations/", ConversationListCreateView.as_view(), name="ai-conversations"),
    path("conversations/<uuid:pk>/", ConversationDetailView.as_view(), name="ai-conversation-detail"),
    path("documents/", KnowledgeDocumentListView.as_view(), name="ai-documents"),
    path("documents/upload/", KnowledgeDocumentUploadView.as_view(), name="ai-document-upload"),
    path("documents/<uuid:pk>/", KnowledgeDocumentDeleteView.as_view(), name="ai-document-delete"),
    path("feedback/", MessageFeedbackView.as_view(), name="ai-feedback"),
]
