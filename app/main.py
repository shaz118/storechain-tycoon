import base64
import hashlib
import hmac
import re
import secrets
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from app.db import load_game_catalog, load_player_record, save_player_record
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

PLAYER_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{3,24}$")
PBKDF2_ITERATIONS = 200_000


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def _verify_password(password: str, stored_hash: str | None) -> bool:
    if not stored_hash or "$" not in stored_hash:
        return False
    try:
        _, iter_str, salt_b64, hash_b64 = stored_hash.split("$", 3)
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iter_str))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _validate_credentials(player_id: str, password: str) -> str:
    clean_id = player_id.strip()
    if not PLAYER_ID_RE.match(clean_id):
        raise HTTPException(
            status_code=400,
            detail="Player ID must be 3–24 characters (letters, numbers, _ or -).",
        )
    if len(password) < 4 or len(password) > 64:
        raise HTTPException(
            status_code=400,
            detail="Password must be between 4 and 64 characters.",
        )
    return clean_id


class AuthRequest(BaseModel):
    player_id: str
    password: str


class ActionRequest(BaseModel):
    player_id: str
    password: str
    action: str
    payload: dict = {}


def _build_payload(player_id: str, state: dict, catalog: dict) -> dict:
    total_assets = compute_total_assets(state)
    total_debt = compute_total_debt(state)
    return {
        "player_id": player_id,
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


@app.post("/api/auth/register")
def register_player(req: AuthRequest):
    clean_id = _validate_credentials(req.player_id, req.password)
    try:
        existing = load_player_record(clean_id)
        if existing:
            raise HTTPException(status_code=409, detail="Player ID already exists. Please log in instead.")

        catalog = load_game_catalog()
        state = create_initial_state(catalog)
        pw_hash = _hash_password(req.password)
        save_player_record(clean_id, state, password_hash=pw_hash)
        return _build_payload(clean_id, state, catalog)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/auth/login")
def login_player(req: AuthRequest):
    clean_id = _validate_credentials(req.player_id, req.password)
    try:
        record = load_player_record(clean_id)
        if not record:
            raise HTTPException(status_code=404, detail="Player ID not found. Create a new account first.")
        if not _verify_password(req.password, record.get("password_hash")):
            raise HTTPException(status_code=401, detail="Incorrect password for this Player ID.")

        catalog = load_game_catalog()
        state = record.get("state") or create_initial_state(catalog)
        return _build_payload(clean_id, state, catalog)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/action")
def post_action(req: ActionRequest):
    clean_id = _validate_credentials(req.player_id, req.password)
    try:
        record = load_player_record(clean_id)
        if not record:
            raise HTTPException(status_code=404, detail="Player session not found. Please log in again.")
        if not _verify_password(req.password, record.get("password_hash")):
            raise HTTPException(status_code=401, detail="Invalid session credentials. Please log in again.")

        catalog = load_game_catalog()
        state = record.get("state") or create_initial_state(catalog)
        updated = apply_action(state, req.action, req.payload, catalog)
        save_player_record(clean_id, updated)
        return _build_payload(clean_id, updated, catalog)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
