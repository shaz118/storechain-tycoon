from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from app.db import load_game_catalog, load_player_save, save_player_save
from app.engine import (
    apply_action,
    compute_total_assets,
    compute_total_debt,
    create_initial_state,
)

app = FastAPI(title="Storechain Tycoon API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ActionRequest(BaseModel):
    player_id: str
    action: str
    payload: dict = {}


def _build_payload(state: dict, catalog: dict) -> dict:
    total_assets = compute_total_assets(state)
    total_debt = compute_total_debt(state)
    return {
        "state": state,
        "catalog": catalog,
        "summary": {
            "totalAssets": total_assets,
            "totalDebt": total_debt,
            "netWorth": round(total_assets - total_debt, 2),
        },
    }


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/state/{player_id}")
def get_state(player_id: str):
    try:
        catalog = load_game_catalog()
        state = load_player_save(player_id)
        if not state:
            state = create_initial_state(catalog)
            save_player_save(player_id, state)
        return _build_payload(state, catalog)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/action")
def post_action(req: ActionRequest):
    try:
        catalog = load_game_catalog()
        state = load_player_save(req.player_id)
        if not state:
            state = create_initial_state(catalog)
        updated = apply_action(state, req.action, req.payload, catalog)
        save_player_save(req.player_id, updated)
        return _build_payload(updated, catalog)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
