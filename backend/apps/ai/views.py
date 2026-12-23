import json
import os
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import renderers, status, views
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from apps.accounts.permissions import IsHRAdmin
from apps.audit.services import log_audit_event
from .models import ChatMessage, Conversation, KnowledgeDocument, MessageFeedback
from .serializers import (
    ChatMessageSerializer,
    ChatRequestSerializer,
    ConfirmActionSerializer,
    ConversationDetailSerializer,
    ConversationListSerializer,
    KnowledgeDocumentSerializer,
    KnowledgeDocumentUploadSerializer,
    MessageFeedbackSerializer,
)
from .services.assistant import process_chat_message
from .services.client import get_ai_client
from .services.rag import get_accessible_documents_qs, ingest_knowledge_document
from .services.tools import execute_confirmed_action, get_user_capabilities
from .tasks import process_knowledge_document_task


def _sse_event(event_type: str, data: dict) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data, default=str)}\n\n"


class EventStreamRenderer(renderers.BaseRenderer):
    media_type = "text/event-stream"
    format = "sse"
    charset = "utf-8"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data


class ChatView(views.APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "ai_chat"
    renderer_classes = [renderers.JSONRenderer, EventStreamRenderer]

    def post(self, request):
        serializer = ChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        conv_id = serializer.validated_data.get("conversation_id")
        if conv_id:
            conversation = get_object_or_404(Conversation, pk=conv_id, user=request.user)
        else:
            conversation = Conversation.objects.create(user=request.user)

        want_stream = (
            serializer.validated_data.get("stream", False)
            or "text/event-stream" in (request.headers.get("Accept") or "")
        )

        result = process_chat_message(
            user=request.user,
            conversation=conversation,
            message_text=serializer.validated_data["message"],
            request=request,
        )
        assistant_msg = result["message"]
        msg_data = ChatMessageSerializer(assistant_msg, context={"request": request}).data

        if not want_stream:
            return Response({
                "conversation_id": str(conversation.id),
                "conversation_title": conversation.title,
                "message": msg_data,
            })

        def event_stream():
            yield _sse_event("meta", {
                "conversation_id": str(conversation.id),
                "conversation_title": conversation.title,
                "message_id": str(assistant_msg.id),
            })
            client = get_ai_client()
            for chunk in client.stream_text(assistant_msg.content):
                yield _sse_event("token", {"delta": chunk})
            yield _sse_event("done", {"message": msg_data})

        response = StreamingHttpResponse(event_stream(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response


class ConfirmActionView(views.APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "ai_chat"

    def post(self, request):
        serializer = ConfirmActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        msg = get_object_or_404(
            ChatMessage.objects.select_related("conversation"),
            pk=serializer.validated_data["message_id"],
            conversation__user=request.user,
        )
        if not msg.pending_action or msg.action_status != "PENDING":
            return Response(
                {"detail": "This action is no longer pending confirmation."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        decision = serializer.validated_data["decision"]
        if decision == "CANCEL":
            msg.action_status = "CANCELLED"
            msg.save(update_fields=["action_status"])
            followup = ChatMessage.objects.create(
                conversation=msg.conversation,
                role="ASSISTANT",
                content="Understood — I've cancelled the draft request. Nothing was submitted.",
                intent="action_cancelled",
            )
            return Response({
                "status": "cancelled",
                "message": ChatMessageSerializer(followup, context={"request": request}).data,
            })

        outcome = execute_confirmed_action(request.user, msg.pending_action, request=request)
        msg.action_status = "CONFIRMED"
        msg.save(update_fields=["action_status"])
        followup = ChatMessage.objects.create(
            conversation=msg.conversation,
            role="ASSISTANT",
            content=outcome["message"],
            intent="action_confirmed",
        )
        return Response({
            "status": "confirmed",
            "outcome": outcome,
            "message": ChatMessageSerializer(followup, context={"request": request}).data,
        })


class ConversationListCreateView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Conversation.objects.filter(user=request.user, is_archived=False)
        return Response(ConversationListSerializer(qs, many=True).data)

    def post(self, request):
        title = (request.data.get("title") or "New Conversation").strip()[:200]
        conv = Conversation.objects.create(user=request.user, title=title)
        return Response(ConversationListSerializer(conv).data, status=status.HTTP_201_CREATED)


class ConversationDetailView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        conv = get_object_or_404(Conversation, pk=pk, user=request.user)
        return Response(ConversationDetailSerializer(conv, context={"request": request}).data)

    def delete(self, request, pk):
        conv = get_object_or_404(Conversation, pk=pk, user=request.user)
        conv.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class KnowledgeDocumentListView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = get_accessible_documents_qs(request.user).select_related("uploaded_by", "department")
        category = request.query_params.get("category")
        if category:
            qs = qs.filter(category=category)
        return Response(KnowledgeDocumentSerializer(qs, many=True).data)


class KnowledgeDocumentUploadView(views.APIView):
    permission_classes = [IsHRAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    throttle_scope = "ai_upload"

    def post(self, request):
        serializer = KnowledgeDocumentUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uploaded_file = serializer.validated_data["file"]
        ext = os.path.splitext(uploaded_file.name)[1].lstrip(".").upper()
        doc = KnowledgeDocument.objects.create(
            title=serializer.validated_data["title"],
            description=serializer.validated_data.get("description", ""),
            category=serializer.validated_data.get("category", "HR_POLICY"),
            file=uploaded_file,
            file_name=uploaded_file.name,
            file_type=ext if ext in ("PDF", "DOCX", "TXT") else "TXT",
            file_size=uploaded_file.size,
            version=serializer.validated_data.get("version", "1.0"),
            access_roles=serializer.validated_data.get("access_roles") or [],
            department=serializer.validated_data.get("department"),
            uploaded_by=request.user,
            status="PENDING",
        )

        # Queue Celery background ingestion; fall back to sync if broker is unavailable
        try:
            process_knowledge_document_task.delay(str(doc.id))
        except Exception:
            ingest_knowledge_document(doc.id)
            doc.refresh_from_db()

        log_audit_event(
            actor=request.user,
            module="ai",
            action="UPLOAD",
            entity_type="KnowledgeDocument",
            entity_id=doc.id,
            description=f"Uploaded HR knowledge document '{doc.title}' ({doc.file_type})",
            request=request,
        )
        return Response(KnowledgeDocumentSerializer(doc).data, status=status.HTTP_201_CREATED)


class KnowledgeDocumentDeleteView(views.APIView):
    permission_classes = [IsHRAdmin]

    def delete(self, request, pk):
        doc = get_object_or_404(KnowledgeDocument, pk=pk)
        title = doc.title
        doc.chunks.all().delete()
        doc.is_active = False
        doc.status = "PENDING"
        doc.save(update_fields=["is_active", "status", "updated_at"])
        log_audit_event(
            actor=request.user,
            module="ai",
            action="DELETE",
            entity_type="KnowledgeDocument",
            entity_id=pk,
            description=f"Deleted HR knowledge document '{title}'",
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class CapabilitiesView(views.APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(get_user_capabilities(request.user))


class MessageFeedbackView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = MessageFeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        msg = get_object_or_404(
            ChatMessage,
            pk=serializer.validated_data["message_id"],
            conversation__user=request.user,
        )
        fb, _ = MessageFeedback.objects.update_or_create(
            message=msg,
            user=request.user,
            defaults={
                "rating": serializer.validated_data["rating"],
                "comment": serializer.validated_data.get("comment", ""),
            },
        )
        return Response(MessageFeedbackSerializer(fb).data, status=status.HTTP_200_OK)
