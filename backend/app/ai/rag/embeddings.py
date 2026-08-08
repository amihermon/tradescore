"""Embedding provider used to populate the `embedding` pgvector column on
HTSReference / ADCVDOrder / CROSSRuling rows and to embed query text at
retrieval time. Kept as a single swappable function so the embedding model
can change without touching provider/pipeline code."""
import anthropic

from app.config import get_settings

settings = get_settings()

# Anthropic does not currently offer a first-party embeddings endpoint;
# Claude is used for extraction/classification/generation (see
# app/ai/classification.py) while embeddings for pgvector retrieval come
# from a dedicated embedding model. Swap this out for whatever embedding
# provider the buyer already has a contract with (Voyage AI is Anthropic's
# recommended embeddings partner) — nothing else in the RAG layer changes.
try:
    import voyageai
    _voyage_client = voyageai.Client(api_key=settings.VOYAGE_API_KEY) if settings.VOYAGE_API_KEY else None
except ImportError:
    _voyage_client = None


def embed_text(text: str) -> list[float]:
    return embed_texts([text])[0]


def embed_texts(texts: list[str], input_type: str = "document") -> list[list[float]]:
    """Batch embedding — use this for any bulk ingest (see scripts/ingest_hts.py)
    instead of calling embed_text() in a per-row loop. Voyage accepts many
    texts per request; batching turns an 85k-row ingest from 85k API calls
    into ~700, which is the difference between a run that finishes and one
    that doesn't (or one that blows through rate limits)."""
    if _voyage_client is not None:
        result = _voyage_client.embed(texts, model="voyage-3", input_type=input_type)
        return result.embeddings
    # No embedding provider configured: return zero vectors so pgvector
    # queries don't error, but retrieval will not rank meaningfully. This
    # is a placeholder-data condition, not a production-ready fallback —
    # see README "Data grounding: from sample to production".
    from app.models.reference import EMBEDDING_DIM
    return [[0.0] * EMBEDDING_DIM for _ in texts]
