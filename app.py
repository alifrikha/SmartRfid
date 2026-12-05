"""FastAPI application: smart product intake & RFID/camera AI Agent dashboard."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path

import database as db

BASE_DIR = Path(__file__).resolve().parent

# Initialise schema + seed data before the first request is served.
db.init_db()

app = FastAPI(
    title="Smart Intake Admin",
    description="Tableau de bord admin pour l'agent caméra / RFID.",
    version="1.0.0",
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def _fail_missing(fields: list[str]) -> JSONResponse:
    """Cas 2: partial data detected -> banner + history + 422 response."""
    db.set_event("missing_info", detail="Champs manquants : " + ", ".join(fields) + ". Complétez le formulaire produit.")
    return JSONResponse(
        status_code=422,
        content={
            "code": "missing_info",
            "detail": "Remplir les informations : champs manquants ou invalides.",
            "missing_fields": fields,
            "state": db.get_state(),
        },
    )


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "products": db.list_products(),
            "recent_products": db.list_products()[:5],
            "logs": db.get_logs(20),
            "state": db.get_state(),
            "kpis": db.get_kpis(),
            "event_types": list(db.EVENT_ALIASES),
        },
    )


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "database": str(db.DB_PATH.name),
        "products": len(db.list_products()),
        "state": db.get_state()["badge"],
    }


@app.get("/api/products")
def api_products(q: str = "") -> dict[str, Any]:
    products = db.list_products(q)
    return {"products": products, "count": len(products)}


@app.post("/api/products", status_code=201)
def api_add_product(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    """Add a product. Missing/invalid fields trigger the 'Remplir les informations' state."""
    missing: list[str] = []
    for field in ("name", "sku_or_rfid"):
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip():
            missing.append(field)

    try:
        quantity = int(payload.get("quantity", 0))
        price = float(payload.get("price", 0))
        if quantity < 0 or price < 0:
            missing.append("quantity/price")
    except (TypeError, ValueError):
        missing.append("quantity/price")

    if missing:
        return _fail_missing(sorted(set(missing)))

    data = {
        "name": payload["name"],
        "sku_or_rfid": payload["sku_or_rfid"],
        "category": payload.get("category", "Non classé"),
        "quantity": quantity,
        "price": price,
        "status": payload.get("status", "En stock"),
    }
    try:
        product = db.add_product(data)
    except sqlite3.IntegrityError:
        db.log_event("duplicate_sku", "Référence RFID / SKU déjà existante.", data["sku_or_rfid"])
        raise HTTPException(status_code=409, detail="Cette référence RFID / SKU existe déjà.")

    db.log_event("product_added", "Produit enregistré dans la base de données.", product["name"])
    state = db.notify_product_added(product)
    return {"product": product, "state": state}


@app.delete("/api/products/{product_id}")
def api_delete_product(product_id: int) -> dict[str, Any]:
    product = db.delete_product(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Produit introuvable.")
    db.log_event("product_deleted", "Produit supprimé de la base de données.", product["name"])
    return {"deleted": product, "count": len(db.list_products())}


@app.post("/api/products/{product_id}/increment")
def api_increment_stock(product_id: int, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    try:
        amount = int(payload.get("amount", 1))
    except (TypeError, ValueError):
        amount = 1
    amount = max(1, min(amount, 1000))
    product = db.increment_stock(product_id, amount)
    if product is None:
        raise HTTPException(status_code=404, detail="Produit introuvable.")
    db.log_event("stock_incremented", f"Stock incrémenté de {amount} unité(s).", product["name"])
    return {"product": product}


@app.get("/api/state")
def api_state() -> dict[str, Any]:
    return db.get_state()


@app.get("/api/kpis")
def api_kpis() -> dict[str, Any]:
    return db.get_kpis()


@app.get("/api/logs")
def api_logs(limit: int = 30) -> dict[str, Any]:
    limit = max(1, min(limit, 200))
    return {"logs": db.get_logs(limit)}


@app.post("/api/agent-event")
def api_agent_event(payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    """Endpoint for an external camera / AI agent script.

    Body example: {"event_type": "unclear_piece", "product_name": "Pièce #42"}
    Accepted event types: unclear_piece, missing_info, product_added, ready
    (plus friendly aliases such as 'reposition', 'partial', 'success').
    """
    raw = payload.get("event_type") or payload.get("event") or payload.get("type")
    if not isinstance(raw, str) or not raw.strip():
        raise HTTPException(
            status_code=400,
            detail=f"Champ 'event_type' requis. Valeurs acceptées : {', '.join(sorted(set(db.EVENT_ALIASES)))}",
        )
    try:
        state = db.set_event(
            raw.strip().lower(),
            product_name=payload.get("product_name"),
            detail=payload.get("detail"),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"{exc}. Valeurs acceptées : {', '.join(sorted(set(db.EVENT_ALIASES)))}",
        ) from exc
    return {"state": state, "received": raw}
