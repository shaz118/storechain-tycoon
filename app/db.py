import os
import httpx
from dotenv import load_dotenv

load_dotenv()

_raw_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
if _raw_url.endswith("/rest/v1"):
    _raw_url = _raw_url[: -len("/rest/v1")]

SUPABASE_URL = _raw_url
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()


def _headers() -> dict:
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        raise RuntimeError("Missing SUPABASE_URL or SUPABASE_SERVICE_KEY environment variables.")
    return {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation,resolution=merge-duplicates",
    }


def load_game_catalog() -> dict:
    """Part 1: Fetch lenders, wholesale items, and store tiers from Supabase."""
    with httpx.Client(timeout=10.0) as client:
        lenders_r = client.get(
            f"{SUPABASE_URL}/rest/v1/game_lenders",
            headers=_headers(),
            params={"select": "*", "order": "sort_order.asc"},
        )
        lenders_r.raise_for_status()

        items_r = client.get(
            f"{SUPABASE_URL}/rest/v1/game_items",
            headers=_headers(),
            params={"select": "*", "order": "sort_order.asc"},
        )
        items_r.raise_for_status()

        tiers_r = client.get(
            f"{SUPABASE_URL}/rest/v1/game_store_tiers",
            headers=_headers(),
            params={"select": "*", "order": "tier_index.asc"},
        )
        tiers_r.raise_for_status()

    return {
        "lenders": lenders_r.json(),
        "items": items_r.json(),
        "store_tiers": tiers_r.json(),
    }


def load_player_record(player_id: str) -> dict | None:
    """Part 2: Fetch full player record (player_id, password_hash, state)."""
    url = f"{SUPABASE_URL}/rest/v1/player_saves"
    params = {
        "player_id": f"eq.{player_id}",
        "select": "player_id,password_hash,state",
        "limit": "1",
    }
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(url, headers=_headers(), params=params)
        resp.raise_for_status()
        rows = resp.json()
        return rows[0] if rows else None


def save_player_record(player_id: str, state: dict, password_hash: str | None = None) -> dict:
    """Part 2: Upsert player save and preserve password_hash."""
    url = f"{SUPABASE_URL}/rest/v1/player_saves"
    params = {"on_conflict": "player_id"}
    payload = {
        "player_id": player_id,
        "cash": float(state.get("cash", 0.0)),
        "reputation": int(state.get("reputation", 50)),
        "current_day": int(state.get("day", 1)),
        "state": state,
    }
    if password_hash is not None:
        payload["password_hash"] = password_hash

    with httpx.Client(timeout=10.0) as client:
        resp = client.post(url, headers=_headers(), params=params, json=payload)
        resp.raise_for_status()
        return state
