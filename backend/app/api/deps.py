"""Shared API dependencies: DB session, data snapshot, access control."""
from __future__ import annotations

import hmac

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.services.datastore import Snapshot, store


def snapshot(db: Session = Depends(get_db)) -> Snapshot:
    snap = store.get(db)
    if snap.matrix.empty:
        raise HTTPException(status_code=409, detail="No dataset loaded. Generate or import data first.")
    return snap


def require_api_key(request: Request, x_api_key: str | None = Header(default=None)) -> None:
    """Protect state-changing operator endpoints when DR_API_KEY is configured.

    Constant-time comparison avoids timing attacks. When no key is configured
    the platform runs in open *demo* mode (documented limitation).
    """
    expected = get_settings().api_key
    if not expected:
        return
    if not x_api_key or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key header")


def customer_or_404(snap: Snapshot, customer_id: str) -> dict:
    cust = snap.customers.set_index("id")
    if customer_id not in cust.index:
        raise HTTPException(status_code=404, detail=f"Customer '{customer_id}' not found")
    row = cust.loc[customer_id].to_dict()
    row.pop("generator_profile", None)  # ground truth is never exposed to the operational API
    return {"id": customer_id, **{k: py(v) for k, v in row.items()}}


def py(value):
    """Convert numpy scalars to plain Python types for JSON serialisation."""
    return value.item() if hasattr(value, "item") and not isinstance(value, (str, bytes)) else value
