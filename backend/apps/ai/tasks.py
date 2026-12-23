import logging
from celery import shared_task
from .services.rag import ingest_knowledge_document

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2, default_retry_delay=15)
def process_knowledge_document_task(self, doc_id: str):
    """Background Celery task to extract, chunk, and embed an uploaded HR policy document."""
    try:
        doc = ingest_knowledge_document(doc_id)
        return {"document_id": str(doc.id), "status": doc.status, "chunk_count": doc.chunk_count}
    except Exception as exc:
        logger.exception("Celery task failed for document %s: %s", doc_id, exc)
        raise self.retry(exc=exc)
