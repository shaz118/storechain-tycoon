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
        raise RuntimeError(
            "Missing SUPABASE_URL or SUPABASE_SERVICE_KEY environment variables."
        )
    return {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation,resolution=merge-duplicates",
    }


def load_player_state(player_id: str) -> dict | None:
    url = f"{SUPABASE_URL}/rest/v1/game_saves"
    params = {"player_id": f"eq.{player_id}", "select": "state", "limit": "1"}
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(url, headers=_headers(), params=params)
        resp.raise_for_status()
        rows = resp.json()
        if rows:
            return rows[0].get("state")
        return None


def save_player_state(player_id: str, state: dict) -> dict:
    url = f"{SUPABASE_URL}/rest/v1/game_saves"
    params = {"on_conflict": "player_id"}
    payload = {"player_id": player_id, "state": state}
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(url, headers=_headers(), params=params, json=payload)
        resp.raise_for_status()
        return state
