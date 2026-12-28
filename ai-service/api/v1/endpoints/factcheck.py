import logging
import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.agent.guardrail import is_potential_injection
from app.api.deps import get_cache_service, get_db_pool
from app.schemas.factcheck import FactCheckItem, FactCheckRequest, FactCheckResponse
from app.services.cache_service import RedisCacheService
from app.services.factcheck_service import factcheck_service

logger = logging.getLogger(__name__)
router = APIRouter()

# Verdicts are static, so summaries stay valid until the data, model, or prompt changes
FACTCHECK_CACHE_TTL = 86400
# Raise the version when the prompt, model, or response fields change, so old entries are not served
CACHE_PREFIX = "factcheck:v1"


@router.post("/factcheck", response_model=FactCheckResponse, status_code=status.HTTP_200_OK)
async def factcheck_endpoint(
    payload: FactCheckRequest, 
    request: Request,
    cache_service: RedisCacheService = Depends(get_cache_service),
    db_pool: asyncpg.Pool = Depends(get_db_pool)
):
    """
    Execute semantic rumor verification and claim debunking via pgvector similarity search.
    Enriches matched health claims with AI-synthesized contextual explanations.
    """
    user_query = payload.query.strip()
    if not user_query:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query statement cannot be empty."
        )

    correlation_id = getattr(request.state, "correlation_id", "UNKNOWN")
    # The query is inserted into the Gemini prompt, so apply the same check as /analyze
    if is_potential_injection(user_query):
        logger.warning(f"[{correlation_id}] [ALERT] Potential prompt injection in fact-check query. Request blocked.")
        return FactCheckResponse(status="security_blocked", data=[])

    # Same question with different case or spacing shares one cache entry
    cache_key = cache_service.generate_cache_key(CACHE_PREFIX, " ".join(user_query.lower().split()))
    cached_item = await cache_service.get_json(cache_key)
    if cached_item:
        logger.info(f"[{correlation_id}] [Redis Cache HIT] Fact-check resolved via cache.")
        return FactCheckResponse(status="success", data=[cached_item], cached=True)

    logger.info(f"[{correlation_id}] Executing pgvector factcheck for query: '{user_query}'")
    
    result = await factcheck_service.search(user_query, db_pool, correlation_id=correlation_id)
    
    if not result or not result.get("found"):
        logger.warning(f"[{correlation_id}] No factcheck match found.")
        return FactCheckResponse(status="success", data=[])

    data_list = result.get("data", [])
    if not data_list:
        logger.warning(f"[{correlation_id}] Result data list is empty.")
        return FactCheckResponse(status="success", data=[])
    
    item_dict = data_list[0]

    formatted_item = FactCheckItem(
        id=item_dict.get("id") or correlation_id,
        claim=item_dict.get("matched_claim") or item_dict.get("claim"),
        verdict=item_dict.get("verdict"),
        summary=item_dict.get("summary"),
        explanation=item_dict.get("explanation"),                      # AI-synthesized explanation
        original_explanation=item_dict.get("original_explanation"),    # Ground-truth database source text
        source=item_dict.get("source") or "PUBHEALTH Dataset",
        claim_url=item_dict.get("claim_url", ""),
        score=item_dict.get("score"),
        summary_available=item_dict.get("summary_available", False)
    )

    # Never cache a result without a summary, so the next request tries again
    if formatted_item.summary_available:
        await cache_service.set_json(cache_key, formatted_item.model_dump(), ttl=FACTCHECK_CACHE_TTL)

    # Output resolved claim payload to container stdout / logging stream
    logger.info(
        f"[{correlation_id}] Response payload -> "
        f"Claim: '{formatted_item.claim}', "
        f"Verdict: '{formatted_item.verdict}', "
        f"AI Explanation: '{formatted_item.explanation}'"
    )

    return FactCheckResponse(status="success", data=[formatted_item])