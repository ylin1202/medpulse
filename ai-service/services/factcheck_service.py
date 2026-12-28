import asyncio
import inspect
import logging
import os
import asyncpg
from google import genai
from sentence_transformers import SentenceTransformer

from app.core.config import settings

logger = logging.getLogger(__name__)

# Minimum cosine similarity for a fact-check to be considered relevant
SIMILARITY_THRESHOLD = 0.45

# Dense (pgvector) and sparse (full-text) candidates fused by Reciprocal Rank Fusion.
# RRF only ranks; relevance is decided by cosine similarity.
HYBRID_SEARCH_SQL = """
    WITH dense_candidates AS (
        SELECT id, embedding <=> $1::vector AS distance
        FROM factcheck_vectors
        ORDER BY embedding <=> $1::vector
        LIMIT 20
    ),
    dense_search AS (
        SELECT id, ROW_NUMBER() OVER (ORDER BY distance) AS dense_rank
        FROM dense_candidates
    ),
    sparse_candidates AS (
        SELECT id,
               ts_rank_cd(search_vector, plainto_tsquery('english', $2)) AS text_rank,
               embedding <=> $1::vector AS distance
        FROM factcheck_vectors
        WHERE search_vector @@ plainto_tsquery('english', $2)
        ORDER BY text_rank DESC, distance
        LIMIT 20
    ),
    sparse_search AS (
        SELECT id, ROW_NUMBER() OVER (ORDER BY text_rank DESC, distance) AS sparse_rank
        FROM sparse_candidates
    ),
    fused AS (
        SELECT id,
               COALESCE(1.0 / (60 + d.dense_rank), 0.0) +
               COALESCE(1.0 / (60 + s.sparse_rank), 0.0) AS rrf_score
        FROM dense_search d
        FULL OUTER JOIN sparse_search s USING (id)
    )
    SELECT f.id, f.claim, f.explanation, f.label, f.claim_url, f.main_text, f.sources,
           1 - (f.embedding <=> $1::vector) AS similarity_score,
           fused.rrf_score
    FROM fused
    JOIN factcheck_vectors f USING (id)
    WHERE 1 - (f.embedding <=> $1::vector) >= $3
    ORDER BY fused.rrf_score DESC, similarity_score DESC
    LIMIT $4;
"""


class FactCheckRAGService:
    """Singleton Vector RAG service for evidence-based health rumor verification and claim debunking."""

    def __init__(self, model_name: str = settings.EMBEDDING_MODEL_NAME):
        logger.info(f"[Startup] Initializing embedding model: {model_name}...")
        self.model = SentenceTransformer(model_name)
        
        raw_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
        self.api_key = raw_key.strip().strip('"\'')
        
        if self.api_key:
            self.gemini_client = genai.Client(api_key=self.api_key)
            logger.info("[Startup] Gemini Client initialized successfully.")
        else:
            self.gemini_client = None
            logger.warning("[Startup] GEMINI_API_KEY is empty or not configured!")

    async def _generate_rag_summary(self, user_query: str, matched_data: dict, correlation_id: str) -> str:
        """Generation Stage: Synthesize fact-check context using Gemini with automated retries."""
        if not self.gemini_client:
            return matched_data.get("explanation", "")

        prompt = inspect.cleandoc(f"""
        You are a professional medical fact-checking assistant. Answer the user query clearly and accurately based strictly on the retrieved medical fact-check data.

        ### FACT-CHECK CONTEXT:
        - Original Claim: {matched_data.get('claim', '')}
        - Verdict: {matched_data.get('label', '')}
        - Explanation: {matched_data.get('explanation', '')}
        - Evidence: {str(matched_data.get('main_text') or '')[:600]}

        ### USER QUERY:
        "{user_query}"

        ### REQUIREMENTS:
        1. Clearly state whether the rumor is true, false, or unproven at the beginning.
        2. Synthesize the medical reasoning concisely based on the context provided.
        3. Keep the response concise and objective (around 100-150 words).
        """)

        candidate_models = ["gemini-3.6-flash", "gemini-3.5-flash"]

        for model_name in candidate_models:
            for attempt in range(2):
                try:
                    response = await asyncio.to_thread(
                        lambda m=model_name: self.gemini_client.models.generate_content(
                            model=m,
                            contents=prompt
                        )
                    )
                    if response.text:
                        logger.info(f"[{correlation_id}] Successfully generated summary using {model_name}.")
                        return response.text.strip()
                except Exception as e:
                    logger.warning(f"[{correlation_id}] Model {model_name} attempt {attempt + 1} failed: {e}")
                    if "503" in str(e):
                        await asyncio.sleep(0.5 * (attempt + 1))

        logger.error(f"[{correlation_id}] All Gemini models failed. Falling back to DB explanation.")
        return matched_data.get("explanation", "")

    async def search(
        self, user_query: str, db_pool: asyncpg.Pool, top_k: int = 1, correlation_id: str = "UNKNOWN"
    ) -> dict:
        """
        Execute hybrid search (pgvector + full-text, fused by RRF) across verified claims in PostgreSQL
        and augment matched evidence with AI-synthesized clinical reasoning.
        """
        if not db_pool:
            return {"found": False, "message": "Database connection pool is uninitialized."}
        if not user_query.strip():
            return {"found": False, "message": "Query text cannot be empty."}

        # 1. Retrieval (Embed query and search vector index)
        query_vector = await asyncio.to_thread(
            lambda: self.model.encode([user_query], normalize_embeddings=True)[0].tolist()
        )
        vector_str = f"[{','.join(map(str, query_vector))}]"

        try:
            # SET LOCAL only takes effect inside a transaction
            async with db_pool.acquire() as conn, conn.transaction():
                await conn.execute("SET LOCAL ivfflat.probes = 10;")
                row = await conn.fetchrow(
                    HYBRID_SEARCH_SQL, vector_str, user_query, SIMILARITY_THRESHOLD, top_k
                )

            if not row:
                return {"found": False, "message": "No relevant health fact-check found.", "data": []}

            score = round(float(row["similarity_score"]), 4)
            row_dict = dict(row)

            # 2. Generation (Grounded Synthesis)
            rag_explanation = await self._generate_rag_summary(user_query, row_dict, correlation_id)

            # 3. Extract ground-truth literature context from database
            raw_db_text = (row_dict.get("explanation") or row_dict.get("main_text") or "").strip()
            
            # Prioritize sources metadata column
            raw_sources = (row_dict.get("sources") or row_dict.get("claim_url") or "").strip()

            return {
                "found": True,
                "status": "success",
                "data": [{
                    "id": str(row_dict.get("id", "")),
                    "matched_claim": row_dict.get("claim", ""),
                    "claim": row_dict.get("claim", ""),
                    "verdict": str(row_dict.get("label", "UNVERIFIED")).upper(),
                    "explanation": rag_explanation,                    # AI-synthesized explanation for modal preview
                    "original_explanation": raw_db_text,               # PUBHEALTH literature source text for details view
                    "summary": rag_explanation[:150] + "..." if len(rag_explanation) > 150 else rag_explanation,
                    "claim_url": raw_sources,                          # Full source reference URL
                    "source": raw_sources,                             # Evidence source
                    "sources": raw_sources,
                    "score": score,
                }]
            }
        
        except Exception as e:
            logger.error(f"[{correlation_id}] RAG retrieval failed: {e}", exc_info=True)
            return {"found": False, "message": str(e), "data": []}


factcheck_service = FactCheckRAGService()