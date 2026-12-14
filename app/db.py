import os
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


def load_player_state(player_id: str) -> dict | None:
    res = (
        supabase.table("game_saves")
        .select("state")
        .eq("player_id", player_id)
        .limit(1)
        .execute()
    )
    if res.data:
        return res.data[0]["state"]
    return None


def save_player_state(player_id: str, state: dict) -> dict:
    supabase.table("game_saves").upsert(
        {"player_id": player_id, "state": state}
    ).execute()
    return state
