import logging
import re
from django.conf import settings
from django.db import connection, models, transaction
from django.utils import timezone
from apps.accounts.permissions import ROLE_HR_ADMIN, ROLE_SUPER_ADMIN, get_employee_for_user
from apps.ai.models import DocumentChunk, KnowledgeDocument
from .client import cosine_similarity, get_ai_client

logger = logging.getLogger(__name__)


def _estimate_tokens(text: str) -> int:
    return max(1, len((text or "").split()))


def extract_segments_from_file(file_path: str, file_type: str) -> list[dict]:
    """
    Extract text segments preserving page numbers / section titles.
    Returns list of {"text": str, "page_number": int | None, "section_title": str}.
    """
    ftype = (file_type or "").upper()
    segments: list[dict] = []

    if ftype == "PDF":
        from pypdf import PdfReader

        reader = PdfReader(file_path)
        for idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                first_line = text.splitlines()[0].strip()[:120]
                section = first_line if len(first_line) < 90 else ""
                segments.append({
                    "text": text,
                    "page_number": idx,
                    "section_title": section,
                })
        return segments

    if ftype == "DOCX":
        import docx

        doc = docx.Document(file_path)
        current_section = ""
        buf: list[str] = []
        for para in doc.paragraphs:
            t = (para.text or "").strip()
            if not t:
                continue
            style_name = (getattr(para.style, "name", "") or "").lower()
            if "heading" in style_name:
                if buf:
                    segments.append({
                        "text": "\n".join(buf),
                        "page_number": None,
                        "section_title": current_section,
                    })
                    buf = []
                current_section = t[:200]
            else:
                buf.append(t)
        if buf:
            segments.append({
                "text": "\n".join(buf),
                "page_number": None,
                "section_title": current_section,
            })
        # Also extract table content
        for table in doc.tables:
            rows_text = []
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    rows_text.append(" | ".join(cells))
            if rows_text:
                segments.append({
                    "text": "\n".join(rows_text),
                    "page_number": None,
                    "section_title": current_section or "Table",
                })
        return segments

    if ftype == "TXT":
        with open(file_path, "rb") as f:
            raw = f.read()
        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError:
            content = raw.decode("latin-1", errors="ignore")
        # Split on markdown-style headings or blank double newlines
        blocks = re.split(r"\n{2,}", content.strip())
        current_section = ""
        for block in blocks:
            b = block.strip()
            if not b:
                continue
            first_line = b.splitlines()[0].strip()
            if first_line.startswith("#"):
                current_section = first_line.lstrip("# ").strip()[:200]
            segments.append({
                "text": b,
                "page_number": None,
                "section_title": current_section,
            })
        return segments

    raise ValueError(f"Unsupported file type: {file_type}")


def chunk_segments(
    segments: list[dict],
    *,
    max_chars: int = 1200,
    overlap_chars: int = 180,
) -> list[dict]:
    """Split extracted segments into meaningful overlapping chunks."""
    chunks: list[dict] = []
    for seg in segments:
        text = re.sub(r"\s+", " ", (seg.get("text") or "")).strip()
        if not text:
            continue
        section_title = seg.get("section_title", "")
        page_number = seg.get("page_number")

        if len(text) <= max_chars:
            chunks.append({
                "content": text,
                "section_title": section_title,
                "page_number": page_number,
                "token_count": _estimate_tokens(text),
            })
            continue

        start = 0
        while start < len(text):
            end = min(len(text), start + max_chars)
            if end < len(text):
                # Prefer breaking at sentence boundary
                boundary = max(
                    text.rfind(". ", start, end),
                    text.rfind("? ", start, end),
                    text.rfind("! ", start, end),
                    text.rfind("; ", start, end),
                )
                if boundary > start + (max_chars // 2):
                    end = boundary + 1
            piece = text[start:end].strip()
            if piece:
                chunks.append({
                    "content": piece,
                    "section_title": section_title,
                    "page_number": page_number,
                    "token_count": _estimate_tokens(piece),
                })
            if end >= len(text):
                break
            start = max(start + 1, end - overlap_chars)
    return chunks


def ingest_knowledge_document(doc_id) -> KnowledgeDocument:
    doc = KnowledgeDocument.objects.get(pk=doc_id)
    doc.status = "PROCESSING"
    doc.error_message = ""
    doc.save(update_fields=["status", "error_message", "updated_at"])

    try:
        segments = extract_segments_from_file(doc.file.path, doc.file_type)
        chunk_dicts = chunk_segments(segments)
        if not chunk_dicts:
            raise ValueError("No readable text could be extracted from this document.")

        ai_client = get_ai_client()
        texts = [c["content"] for c in chunk_dicts]
        embeddings = ai_client.embed_texts(texts)

        with transaction.atomic():
            doc.chunks.all().delete()
            chunk_objs = [
                DocumentChunk(
                    document=doc,
                    chunk_index=i,
                    content=c["content"],
                    section_title=c["section_title"],
                    page_number=c["page_number"],
                    token_count=c["token_count"],
                    embedding=embeddings[i] if i < len(embeddings) else [],
                    embedding_model=ai_client.embedding_model if ai_client.is_configured else "local-hash",
                    metadata={
                        "category": doc.category,
                        "document_title": doc.title,
                        "version": doc.version,
                    },
                )
                for i, c in enumerate(chunk_dicts)
            ]
            DocumentChunk.objects.bulk_create(chunk_objs, batch_size=100)
            doc.chunk_count = len(chunk_objs)
            doc.status = "READY"
            doc.processed_at = timezone.now()
            doc.save(update_fields=["chunk_count", "status", "processed_at", "updated_at"])
        return doc
    except Exception as exc:
        logger.exception("Failed ingesting KnowledgeDocument %s: %s", doc_id, exc)
        doc.status = "FAILED"
        doc.error_message = str(exc)[:1000]
        doc.save(update_fields=["status", "error_message", "updated_at"])
        raise


def get_accessible_documents_qs(user):
    """Return KnowledgeDocument queryset strictly filtered by user's role & department."""
    base_qs = KnowledgeDocument.objects.filter(is_active=True)
    if not user or not user.is_authenticated:
        return base_qs.none()
    if user.has_role(ROLE_SUPER_ADMIN, ROLE_HR_ADMIN):
        return base_qs

    emp = get_employee_for_user(user)
    user_dept_id = emp.department_id if emp else None
    user_roles = set(user.role_codes)

    dept_qs = base_qs.filter(
        models.Q(department__isnull=True) | models.Q(department_id=user_dept_id)
    ).only("id", "access_roles")
    allowed_ids = []
    for doc in dept_qs:
        req_roles = doc.access_roles or []
        if not req_roles or user_roles.intersection(req_roles):
            allowed_ids.append(doc.id)
    return base_qs.filter(id__in=allowed_ids)


_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "explain", "for", "from", "give", "how", "in", "is", "it", "me", "my",
    "of", "on", "or", "our", "please", "show", "tell", "that", "the", "this",
    "to", "us", "what", "when", "where", "which", "who", "with", "about",
}


def _keyword_overlap_score(query: str, content: str) -> float:
    tokens = {t for t in re.findall(r"[a-z0-9]{2,}", (query or "").lower())}
    q_tokens = tokens - _STOPWORDS or tokens
    if not q_tokens:
        return 0.0
    c_tokens = set(re.findall(r"[a-z0-9]{2,}", (content or "").lower()))
    if not c_tokens:
        return 0.0
    return len(q_tokens & c_tokens) / len(q_tokens)


def _try_pgvector_search(doc_ids: list, query_vec: list[float], top_k: int):
    """Use pgvector cosine distance if running on PostgreSQL with the extension installed."""
    if connection.vendor != "postgresql" or not doc_ids or not query_vec:
        return None
    try:
        vec_literal = "[" + ",".join(f"{float(x):.6f}" for x in query_vec) + "]"
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT c.id,
                           1 - ((c.embedding::text)::vector <=> %s::vector) AS score
                    FROM ai_documentchunk c
                    WHERE c.document_id = ANY(%s)
                      AND jsonb_array_length(c.embedding) = %s
                    ORDER BY (c.embedding::text)::vector <=> %s::vector
                    LIMIT %s
                    """,
                    [vec_literal, [str(i) for i in doc_ids], len(query_vec), vec_literal, top_k],
                )
                return cursor.fetchall()
    except Exception as exc:
        logger.debug("pgvector SQL unavailable, using portable cosine search: %s", exc)
        return None


def retrieve_relevant_chunks(
    user,
    query: str,
    *,
    top_k: int | None = None,
    min_score: float | None = None,
    category: str | None = None,
) -> list[dict]:
    """
    Retrieve top-k RBAC-authorized policy document chunks for a query.
    Always filters documents by user permissions BEFORE scoring.
    """
    top_k = top_k or int(getattr(settings, "AI_RAG_TOP_K", 5))
    min_score = float(getattr(settings, "AI_RAG_MIN_SCORE", 0.20)) if min_score is None else min_score

    docs_qs = get_accessible_documents_qs(user).filter(status="READY")
    if category:
        docs_qs = docs_qs.filter(category=category)
    doc_ids = list(docs_qs.values_list("id", flat=True))
    if not doc_ids:
        return []

    ai_client = get_ai_client()
    query_vec = ai_client.embed_query(query)

    # Attempt PostgreSQL pgvector acceleration first
    pg_rows = _try_pgvector_search(doc_ids, query_vec, top_k * 2)
    scored: list[tuple[float, DocumentChunk]] = []

    if pg_rows is not None:
        chunk_map = DocumentChunk.objects.select_related("document").in_bulk([r[0] for r in pg_rows])
        for cid, vec_score in pg_rows:
            chunk = chunk_map.get(cid)
            if not chunk:
                continue
            kw_score = _keyword_overlap_score(query, f"{chunk.section_title} {chunk.content}")
            hybrid = round(float(vec_score) * 0.7 + kw_score * 0.3, 4)
            if hybrid >= min_score or kw_score >= 0.35:
                scored.append((hybrid, chunk))
    else:
        chunks = DocumentChunk.objects.select_related("document").filter(document_id__in=doc_ids)
        for chunk in chunks:
            vec_score = cosine_similarity(query_vec, chunk.embedding or [])
            kw_score = _keyword_overlap_score(query, f"{chunk.section_title} {chunk.content}")
            hybrid = round(vec_score * 0.65 + kw_score * 0.35, 4)
            if hybrid >= min_score or kw_score >= 0.35:
                scored.append((hybrid, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    results = []
    for score, chunk in scored[:top_k]:
        results.append({
            "chunk_id": chunk.id,
            "document_id": str(chunk.document_id),
            "document_title": chunk.document.title,
            "category": chunk.document.category,
            "version": chunk.document.version,
            "section_title": chunk.section_title,
            "page_number": chunk.page_number,
            "content": chunk.content,
            "score": score,
        })
    return results
