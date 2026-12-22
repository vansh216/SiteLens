from fastapi import APIRouter

from app.schemas import CompareRequest, CompareResponse

router = APIRouter()


@router.post("", response_model=CompareResponse)
async def compare_websites(payload: CompareRequest) -> CompareResponse:
    """Compare 2 to 5 ingested websites side-by-side (placeholder)."""
    raise NotImplementedError("Comparison pipeline will be implemented in Phase 3.")
