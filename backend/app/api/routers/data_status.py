from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.ingestion.updates import data_status

router = APIRouter(tags=["data"])


class DataStatusOut(BaseModel):
    results_updated_at: datetime | None
    odds_updated_at: datetime | None
    last_result_at: datetime | None
    upcoming_matches: int
    upcoming_with_odds: int
    warnings: list[str]


@router.get("/data-status", response_model=DataStatusOut)
def get_data_status(db: Session = Depends(get_db)):
    """How fresh the downloaded data is, with ready-to-show warnings."""
    return DataStatusOut(**vars(data_status(db)))
