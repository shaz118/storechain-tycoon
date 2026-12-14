from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from app.db import load_player_state, save_player_state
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


def _format_response(state: dict) -> dict:
    return {
        "state": state,
        "summary": {
            "totalAssets": compute_total_assets(state),
            "totalDebt": compute_total_debt(state),
            "netWorth": round(compute_total_assets(state) - compute_total_debt(state), 2),
        },
    }


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/state/{player_id}")
def get_state(player_id: str):
    state = load_player_state(player_id)
    if not state:
        state = create_initial_state()
        save_player_state(player_id, state)
    return _format_response(state)


@app.post("/api/action")
def post_action(req: ActionRequest):
    state = load_player_state(req.player_id)
    if not state:
        state = create_initial_state()
    try:
        updated_state = apply_action(state, req.action, req.payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    save_player_state(req.player_id, updated_state)
    return _format_response(updated_state)
