from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.api.deps import DB, CurrentUser
from app.models import AudioAsset
from app.services import entitlements
from app.services.content import is_visible
from app.services.storage import get_storage

router = APIRouter(prefix="/media", tags=["media"])


@router.get("/audio/{asset_id}")
def get_audio(asset_id: int, db: DB, user: CurrentUser) -> FileResponse:
    asset = db.get(AudioAsset, asset_id)
    if asset is None or not (is_visible(asset.status) or entitlements.is_staff(user)):
        raise HTTPException(404, "Audio not found")
    path = get_storage().path_for(asset.storage_key)
    if not path.exists():
        raise HTTPException(404, "Audio file missing")
    return FileResponse(path, media_type=asset.mime_type, headers={"Cache-Control": "private, max-age=3600"})
