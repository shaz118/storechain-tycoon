import copy
import math
import random
import uuid

MAX_AISLES_PER_SPACE = 2
MAX_SHELVES_PER_AISLE = 2
SHELF_CAPACITY = 50

SPACE_UNIT_COST = 1500.0
AISLE_UNIT_COST = 600.0
SHELF_UNIT_COST = 350.0

PRICING_MULTIPLIERS = {
    "budget": {"price": 0.85, "demand": 1.35},
    "standard": {"price": 1.00, "demand": 1.00},
    "premium": {"price": 1.25, "demand": 0.72},
}

DEFAULT_LENDERS = [
    {
        "id": "metro",
        "name": "Metro Community Bank",
        "profile": "Low-rate starter credit for new store founders building initial capital.",
        "risk_tier": "Conservative",
        "daily_rate": 0.01,
        "min_amount": 500,
        "max_amount": 20000,
        "min_rep": 0,
    },
    {
        "id": "apex",
        "name": "Apex Commercial Capital",
        "profile": "Mid-tier business credit for scaling bulk stock and multi-branch growth.",
        "risk_tier": "Moderate",
        "daily_rate": 0.022,
        "min_amount": 2000,
        "max_amount": 75000,
        "min_rep": 50,
    },
    {
        "id": "vanguard",
        "name": "Vanguard Venture Credit",
        "profile": "High-limit rapid capital at steep daily interest for aggressive expansion.",
        "risk_tier": "High Risk",
        "daily_rate": 0.045,
        "min_amount": 5000,
        "max_amount": 200000,
        "min_rep": 40,
    },
]

DEFAULT_ITEMS = [
    {"id": "coffee", "name": "Artisan Coffee", "category": "Beverages", "base_wholesale": 8.0, "base_retail": 15.0},
    {"id": "snacks", "name": "Organic Snacks", "category": "Grocery", "base_wholesale": 4.0, "base_retail": 8.5},
    {"id": "tech", "name": "Gadget Accessories", "category": "Electronics", "base_wholesale": 18.0, "base_retail": 34.0},
    {"id": "drinks", "name": "Craft Sodas", "category": "Beverages", "base_wholesale": 3.0, "base_retail": 6.5},
    {"id": "home", "name": "Home Essentials", "category": "Household", "base_wholesale": 11.0, "base_retail": 21.0},
]

DEFAULT_STORE_TIERS = [
    {"tier_index": 1, "label": "Corner Starter Store", "purchase_cost": 5000.0, "preset_spaces": 2, "daily_overhead": 120.0},
    {"tier_index": 2, "label": "Neighborhood Branch", "purchase_cost": 7500.0, "preset_spaces": 1, "daily_overhead": 165.0},
    {"tier_index": 3, "label": "Market District Store", "purchase_cost": 11000.0, "preset_spaces": 3, "daily_overhead": 220.0},
    {"tier_index": 4, "label": "Urban Hub Store", "purchase_cost": 15500.0, "preset_spaces": 2, "daily_overhead": 290.0},
    {"tier_index": 5, "label": "Flagship Superstore", "purchase_cost": 21000.0, "preset_spaces": 4, "daily_overhead": 370.0},
]


def _make_empty_shelf() -> dict:
    return {"items": {}}


def _make_empty_aisle() -> dict:
    return {"shelves": [_make_empty_shelf(), _make_empty_shelf()]}


def _make_empty_space() -> dict:
    return {"aisles": [_make_empty_aisle(), _make_empty_aisle()]}


def _shelf_used(shelf: dict) -> int:
    return sum(int(q or 0) for q in (shelf.get("items") or {}).values())


def _get_tier_for_next_store(state: dict, catalog: dict) -> dict:
    tiers = catalog.get("store_tiers") or DEFAULT_STORE_TIERS
    idx = len(state.get("stores", []))
    if idx < len(tiers):
        return tiers[idx]
    last = tiers[-1]
    extra = idx - len(tiers) + 1
    return {
        "tier_index": idx + 1,
        "label": f"Expansion Store #{idx + 1}",
        "purchase_cost": round(float(last["purchase_cost"]) * (1.25 ** extra), 2),
        "preset_spaces": int(last.get("preset_spaces", 2)),
        "daily_overhead": round(float(last.get("daily_overhead", 250.0)) + extra * 50.0, 2),
    }


def _record_day_demand_history(state: dict, day: int, pricing: str = "standard") -> dict:
    """Appends each product's demand multiplier for `day` into state['itemDemandHistory']."""
    history = state.setdefault("itemDemandHistory", {})
    market = state.get("market") or []

    for item in market:
        item_id = item.get("id")
        if not item_id:
            continue
        mult = compute_product_demand_multiplier(item_id, day, pricing)
        series = history.setdefault(item_id, [])
        if not series or series[-1].get("day") != day:
            series.append({"day": day, "multiplier": mult})
        else:
            series[-1]["multiplier"] = mult
        if len(series) > 21:
            history[item_id] = series[-21:]

    return history


def create_initial_state(catalog: dict | None = None) -> dict:
    cat = catalog or {}
    lenders = cat.get("lenders") or DEFAULT_LENDERS
    items = cat.get("items") or DEFAULT_ITEMS
    tiers = cat.get("store_tiers") or DEFAULT_STORE_TIERS

    market = [
        {
            "id": it["id"],
            "name": it["name"],
            "category": it["category"],
            "wholesale": float(it["base_wholesale"]),
            "retail": float(it["base_retail"]),
            "trend": 0.0,
        }
        for it in items
    ]

    state = {
        "day": 1,
        "cash": 0.0,
        "reputation": 50,
        "activeStoreId": None,
        "stores": [],
        "loans": [],
        "market": market,
        "lenders": lenders,
        "storeTiers": tiers,
        "itemDemandHistory": {},
        "lastDayReport": {
            "day": 0,
            "revenue": 0.0,
            "cogs": 0.0,
            "operatingCost": 0.0,
            "interestCost": 0.0,
            "netProfit": 0.0,
            "customers": 0,
        },
        "history": {
            "revenue": [0],
            "profit": [0],
            "customers": [0],
            "cash": [0],
            "netWorth": [0],
        },
        "events": [
            {
                "day": 1,
                "title": "Blank Slate Ready",
                "desc": "Start with $0 cash and 0 stores. Borrow from a Money Lender, buy a store, add aisles & shelves, and stock up.",
            }
        ],
    }
    _record_day_demand_history(state, day=1, pricing="standard")
    return state


def _get_store(state: dict, store_id: str | None = None) -> dict:
    target = store_id or state.get("activeStoreId")
    for s in state.get("stores", []):
        if s["id"] == target:
            return s
    raise ValueError("No active store found. Buy a store first.")


def _total_shelf_units_for_store(store: dict) -> int:
    total = 0
    for sp in store.get("layout", {}).get("spaces", []):
        for al in sp.get("aisles", []):
            for sh in al.get("shelves", []):
                total += _shelf_used(sh)
    return total


def compute_total_assets(state: dict) -> float:
    cash = float(state.get("cash", 0.0))
    stores = state.get("stores", [])
    store_val = 0.0
    inv_val = 0.0

    for st in stores:
        store_val += float(st.get("purchaseCost", 5000.0))
        spaces = st.get("layout", {}).get("spaces", [])
        aisles_count = sum(len(sp.get("aisles", [])) for sp in spaces)
        shelves_count = sum(len(al.get("shelves", [])) for sp in spaces for al in sp.get("aisles", []))
        store_val += len(spaces) * SPACE_UNIT_COST + aisles_count * AISLE_UNIT_COST + shelves_count * SHELF_UNIT_COST

        for br in st.get("backroom", []):
            inv_val += int(br.get("qty", 0)) * float(br.get("unitCost", 0.0))
        for sp in spaces:
            for al in sp.get("aisles", []):
                for sh in al.get("shelves", []):
                    for item_id, qty in (sh.get("items") or {}).items():
                        q = int(qty or 0)
                        unit_cost = next((b["unitCost"] for b in st.get("backroom", []) if b["id"] == item_id), 0.0)
                        inv_val += q * float(unit_cost)

    return round(cash + store_val + inv_val, 2)


def compute_total_debt(state: dict) -> float:
    return round(sum(float(l.get("remaining", 0.0)) for l in state.get("loans", [])), 2)


def apply_action(state: dict, action: str, payload: dict, catalog: dict | None = None) -> dict:
    s = copy.deepcopy(state)
    cat = catalog or {}
    if cat.get("lenders"):
        s["lenders"] = cat["lenders"]
    if cat.get("store_tiers"):
        s["storeTiers"] = cat["store_tiers"]

    if action == "reset_game":
        return create_initial_state(cat)

    elif action == "take_loan":
        lender_id = payload.get("lenderKey") or payload.get("lenderId")
        amount = float(payload.get("amount", 0))
        lender = next((l for l in s.get("lenders", DEFAULT_LENDERS) if l["id"] == lender_id), None)
        if not lender:
            raise ValueError("Unknown money lender")
        if int(s.get("reputation", 50)) < int(lender.get("min_rep", 0)):
            raise ValueError(f"{lender['name']} requires reputation {lender['min_rep']}+")
        min_amt = float(lender["min_amount"])
        max_amt = float(lender["max_amount"])
        if amount < min_amt or amount > max_amt:
            raise ValueError(f"Loan amount must be between ${min_amt:,.0f} and ${max_amt:,.0f}")

        s["cash"] = round(float(s["cash"]) + amount, 2)
        s["loans"].append({
            "id": f"loan-{uuid.uuid4().hex[:6]}",
            "lenderId": lender["id"],
            "lender": lender["name"],
            "principal": amount,
            "remaining": amount,
            "dailyRate": float(lender["daily_rate"]),
            "dayTaken": s["day"],
        })
        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]
        s["events"].insert(0, {
            "day": s["day"],
            "title": "Loan Funded",
            "desc": f"Borrowed ${amount:,.2f} from {lender['name']} ({float(lender['daily_rate'])*100:.1f}%/day).",
        })

    elif action == "repay_loan":
        loan_id = payload.get("loanId")
        amount = float(payload.get("amount", 0))
        if amount <= 0:
            raise ValueError("Repayment amount must be greater than zero")
        if float(s["cash"]) < amount:
            raise ValueError("Insufficient cash in hand")

        if loan_id:
            loan = next((l for l in s["loans"] if l["id"] == loan_id), None)
            if not loan:
                raise ValueError("Loan not found")
            pay = min(amount, float(loan["remaining"]), float(s["cash"]))
            loan["remaining"] = round(float(loan["remaining"]) - pay, 2)
            s["cash"] = round(float(s["cash"]) - pay, 2)
        else:
            rem_pay = min(amount, float(s["cash"]))
            for loan in sorted(s["loans"], key=lambda x: float(x.get("dailyRate", 0)), reverse=True):
                if rem_pay <= 0:
                    break
                pay = min(rem_pay, float(loan["remaining"]))
                loan["remaining"] = round(float(loan["remaining"]) - pay, 2)
                s["cash"] = round(float(s["cash"]) - pay, 2)
                rem_pay = round(rem_pay - pay, 2)

        s["loans"] = [l for l in s["loans"] if float(l["remaining"]) > 0.01]
        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]

    elif action == "buy_store":
        tier = _get_tier_for_next_store(s, cat)
        cost = float(tier["purchase_cost"])
        if float(s["cash"]) < cost:
            raise ValueError(f"Need ${cost:,.2f} cash to buy a new store")

        raw_name = str(payload.get("name", "")).strip()[:32]
        name = raw_name or f"{tier['label']} #{len(s['stores']) + 1}"
        preset_spaces = max(1, int(tier.get("preset_spaces", 1)))

        s["cash"] = round(float(s["cash"]) - cost, 2)
        new_id = f"store-{uuid.uuid4().hex[:6]}"
        backroom = [
            {
                "id": m["id"],
                "name": m["name"],
                "qty": 0,
                "unitCost": float(m["wholesale"]),
                "retailPrice": float(m["retail"]),
            }
            for m in s.get("market", [])
        ]
        new_store = {
            "id": new_id,
            "name": name,
            "tierLabel": tier["label"],
            "purchaseCost": cost,
            "dailyOverhead": float(tier.get("daily_overhead", 120.0)),
            "isOpen": True,
            "pricing": "standard",
            "backroom": backroom,
            "layout": {
                "spaces": [_make_empty_space() for _ in range(preset_spaces)]
            },
        }
        s["stores"].append(new_store)
        s["activeStoreId"] = new_id
        _record_day_demand_history(s, day=int(s.get("day", 1)), pricing="standard")
        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]
        s["events"].insert(0, {
            "day": s["day"],
            "title": "New Store Purchased",
            "desc": f"Bought '{name}' (${cost:,.2f}) with {preset_spaces} preset space unit(s).",
        })

    elif action == "select_store":
        store_id = payload.get("storeId")
        st = _get_store(s, store_id)
        s["activeStoreId"] = store_id
        _record_day_demand_history(s, day=int(s.get("day", 1)), pricing=st.get("pricing", "standard"))

    elif action == "rename_store":
        store = _get_store(s, payload.get("storeId"))
        new_name = str(payload.get("name", "")).strip()[:32]
        if not new_name:
            raise ValueError("Store name cannot be empty")
        store["name"] = new_name

    elif action == "toggle_store":
        store = _get_store(s, payload.get("storeId"))
        store["isOpen"] = not bool(store.get("isOpen", True))

    elif action == "set_pricing":
        store = _get_store(s, payload.get("storeId"))
        tier_key = payload.get("pricing")
        if tier_key not in PRICING_MULTIPLIERS:
            raise ValueError("Invalid pricing tier")
        store["pricing"] = tier_key
        _record_day_demand_history(s, day=int(s.get("day", 1)), pricing=tier_key)

    elif action == "buy_space":
        store = _get_store(s, payload.get("storeId"))
        if float(s["cash"]) < SPACE_UNIT_COST:
            raise ValueError(f"Need ${SPACE_UNIT_COST:,.2f} cash for 1 Space unit")
        s["cash"] = round(float(s["cash"]) - SPACE_UNIT_COST, 2)
        store["layout"]["spaces"].append(_make_empty_space())
        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]

    elif action == "buy_aisle":
        store = _get_store(s, payload.get("storeId"))
        space_idx = int(payload.get("spaceIndex", 0))
        spaces = store["layout"]["spaces"]
        if space_idx < 0 or space_idx >= len(spaces):
            raise ValueError("Invalid space selection")
        space = spaces[space_idx]
        if len(space["aisles"]) >= MAX_AISLES_PER_SPACE:
            raise ValueError(f"Space #{space_idx + 1} already has the maximum {MAX_AISLES_PER_SPACE} aisles")
        if float(s["cash"]) < AISLE_UNIT_COST:
            raise ValueError(f"Need ${AISLE_UNIT_COST:,.2f} cash for 1 Aisle")
        s["cash"] = round(float(s["cash"]) - AISLE_UNIT_COST, 2)
        space["aisles"].append(_make_empty_aisle())
        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]

    elif action == "buy_shelf":
        store = _get_store(s, payload.get("storeId"))
        space_idx = int(payload.get("spaceIndex", 0))
        aisle_idx = int(payload.get("aisleIndex", 0))
        spaces = store["layout"]["spaces"]
        if space_idx < 0 or space_idx >= len(spaces):
            raise ValueError("Invalid space selection")
        aisles = spaces[space_idx]["aisles"]
        if aisle_idx < 0 or aisle_idx >= len(aisles):
            raise ValueError("Invalid aisle selection")
        aisle = aisles[aisle_idx]
        if len(aisle["shelves"]) >= MAX_SHELVES_PER_AISLE:
            raise ValueError(f"Aisle {aisle_idx + 1} already has the maximum {MAX_SHELVES_PER_AISLE} shelves")
        if float(s["cash"]) < SHELF_UNIT_COST:
            raise ValueError(f"Need ${SHELF_UNIT_COST:,.2f} cash for 1 Shelf")
        s["cash"] = round(float(s["cash"]) - SHELF_UNIT_COST, 2)
        aisle["shelves"].append(_make_empty_shelf())
        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]

    elif action == "buy_wholesale":
        store = _get_store(s, payload.get("storeId"))
        item_id = payload.get("itemId")
        qty = int(payload.get("qty", 10))
        if qty <= 0:
            raise ValueError("Quantity must be positive")
        market_item = next((m for m in s.get("market", []) if m["id"] == item_id), None)
        if not market_item:
            raise ValueError("Wholesale item not found")

        total_cost = round(float(market_item["wholesale"]) * qty, 2)
        if float(s["cash"]) < total_cost:
            raise ValueError(f"Need ${total_cost:,.2f} cash to buy {qty} {market_item['name']}")

        s["cash"] = round(float(s["cash"]) - total_cost, 2)
        br_item = next((b for b in store["backroom"] if b["id"] == item_id), None)
        if not br_item:
            br_item = {
                "id": market_item["id"],
                "name": market_item["name"],
                "qty": 0,
                "unitCost": float(market_item["wholesale"]),
                "retailPrice": float(market_item["retail"]),
            }
            store["backroom"].append(br_item)

        old_val = int(br_item["qty"]) * float(br_item["unitCost"])
        br_item["qty"] = int(br_item["qty"]) + qty
        br_item["unitCost"] = round((old_val + total_cost) / br_item["qty"], 2)
        br_item["retailPrice"] = float(market_item["retail"])
        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]

    elif action == "place_on_shelf":
        store = _get_store(s, payload.get("storeId"))
        space_idx = int(payload.get("spaceIndex", 0))
        aisle_idx = int(payload.get("aisleIndex", 0))
        shelf_idx = int(payload.get("shelfIndex", 0))
        item_id = payload.get("itemId")
        qty = int(payload.get("qty", 10))
        if qty <= 0:
            raise ValueError("Quantity must be positive")

        br_item = next((b for b in store["backroom"] if b["id"] == item_id), None)
        if not br_item or int(br_item["qty"]) <= 0:
            raise ValueError("No stock of this item in Backroom")

        spaces = store["layout"]["spaces"]
        if space_idx < 0 or space_idx >= len(spaces):
            raise ValueError("Invalid space")
        aisles = spaces[space_idx]["aisles"]
        if aisle_idx < 0 or aisle_idx >= len(aisles):
            raise ValueError("Invalid aisle")
        shelves = aisles[aisle_idx]["shelves"]
        if shelf_idx < 0 or shelf_idx >= len(shelves):
            raise ValueError("Invalid shelf")

        shelf = shelves[shelf_idx]
        free_space = SHELF_CAPACITY - _shelf_used(shelf)
        if free_space <= 0:
            raise ValueError("Shelf is already full (50/50 items)")

        move = min(qty, int(br_item["qty"]), free_space)
        br_item["qty"] = int(br_item["qty"]) - move
        items_map = shelf.setdefault("items", {})
        items_map[item_id] = int(items_map.get(item_id, 0)) + move

    elif action == "next_day":
        s = _simulate_day(s)

    else:
        raise ValueError(f"Unknown action: {action}")

    return s


def _simulate_day(s: dict) -> dict:
    completed_day = int(s["day"])
    s["day"] = completed_day + 1

    day_revenue = 0.0
    day_cogs = 0.0
    day_operating = 0.0
    day_customers = 0

    for store in s.get("stores", []):
        overhead = float(store.get("dailyOverhead", 120.0))
        day_operating += overhead

        if not store.get("isOpen", True):
            continue

        pricing_key = store.get("pricing", "standard")
        pricing_cfg = PRICING_MULTIPLIERS.get(pricing_key, PRICING_MULTIPLIERS["standard"])
        rep_mod = 0.65 + (int(s.get("reputation", 50)) / 100.0) * 0.75
        stocked_units = _total_shelf_units_for_store(store)
        stock_factor = 0.35 + min(1.0, stocked_units / 100.0) * 0.65

        visitors = int(random.randint(30, 55) * pricing_cfg["demand"] * rep_mod * stock_factor)
        day_customers += visitors

        # Collect available shelf units by item_id
        shelf_refs: list[tuple[dict, str]] = []
        for sp in store.get("layout", {}).get("spaces", []):
            for al in sp.get("aisles", []):
                for sh in al.get("shelves", []):
                    for item_id, q in (sh.get("items") or {}).items():
                        if int(q or 0) > 0:
                            shelf_refs.append((sh, item_id))

        # Weight item selection by each product's deterministic day demand multiplier
        item_weights = [
            max(0.1, compute_product_demand_multiplier(item_id, completed_day, pricing_key))
            for _, item_id in shelf_refs
        ]

        # Simulate customer purchases from shelves
        sales_by_item: dict[str, int] = {}
        for _ in range(visitors):
            if not shelf_refs:
                break
            sh, item_id = random.choices(shelf_refs, weights=item_weights, k=1)[0]
            avail = int(sh["items"].get(item_id, 0))
            if avail > 0:
                buy_qty = min(avail, random.randint(1, 2))
                sh["items"][item_id] = avail - buy_qty
                sales_by_item[item_id] = sales_by_item.get(item_id, 0) + buy_qty

        for item_id, sold in sales_by_item.items():
            m_item = next((m for m in s.get("market", []) if m["id"] == item_id), None)
            br_item = next((b for b in store.get("backroom", []) if b["id"] == item_id), None)
            retail_base = float(m_item["retail"]) if m_item else 10.0
            unit_cost = float(br_item["unitCost"]) if br_item else (float(m_item["wholesale"]) if m_item else 5.0)
            sale_price = round(retail_base * pricing_cfg["price"], 2)
            day_revenue += sold * sale_price
            day_cogs += sold * unit_cost

        if sum(sales_by_item.values()) > 0:
            s["reputation"] = min(100, int(s.get("reputation", 50)) + 1)

    interest_cost = 0.0
    for loan in s.get("loans", []):
        interest = round(float(loan["remaining"]) * float(loan["dailyRate"]), 2)
        loan["remaining"] = round(float(loan["remaining"]) + interest, 2)
        interest_cost += interest

    day_revenue = round(day_revenue, 2)
    day_cogs = round(day_cogs, 2)
    day_operating = round(day_operating, 2)
    interest_cost = round(interest_cost, 2)

    day_net_profit = round(day_revenue - day_cogs - day_operating - interest_cost, 2)
    s["cash"] = round(float(s["cash"]) + day_revenue - day_operating, 2)

    s["lastDayReport"] = {
        "day": completed_day,
        "revenue": day_revenue,
        "cogs": day_cogs,
        "operatingCost": day_operating,
        "interestCost": interest_cost,
        "netProfit": day_net_profit,
        "customers": day_customers,
    }

    s["events"].insert(0, {
        "day": s["day"],
        "title": f"Day {completed_day} Closed",
        "desc": f"Rev ${day_revenue:,.2f} • COGS -${day_cogs:,.2f} • Ops -${day_operating:,.2f} • Interest -${interest_cost:,.2f} • Net Profit ${day_net_profit:,.2f}",
    })

    for m in s.get("market", []):
        pct = random.uniform(-0.08, 0.08)
        old_w = float(m["wholesale"])
        new_w = round(max(1.5, old_w * (1.0 + pct)), 2)
        m["trend"] = round(((new_w - old_w) / old_w) * 100.0, 1)
        m["wholesale"] = new_w

    active_store = next((st for st in s.get("stores", []) if st["id"] == s.get("activeStoreId")), None)
    active_pricing = (active_store or {}).get("pricing", "standard")
    _record_day_demand_history(s, day=int(s["day"]), pricing=active_pricing)

    net_worth = round(compute_total_assets(s) - compute_total_debt(s), 2)
    for key, val in [
        ("revenue", day_revenue),
        ("profit", day_net_profit),
        ("customers", day_customers),
        ("cash", s["cash"]),
        ("netWorth", net_worth),
    ]:
        s["history"][key].append(val)
        if len(s["history"][key]) > 14:
            s["history"][key] = s["history"][key][-14:]

    s["events"] = s["events"][:25]
    return s


def compute_product_demand_multiplier(item_id: str, day: int, pricing: str = "standard") -> float:
    """
    Deterministic multi-day seasonality + weekly cycle so players can observe
    repeating waves across days and time wholesale inventory purchases.
    """
    profiles = {
        "coffee": {"period": 6.0, "phase": 0.0, "amp": 0.45, "dow_mod": 0.12},
        "snacks": {"period": 5.0, "phase": 1.3, "amp": 0.40, "dow_mod": 0.15},
        "tech":   {"period": 8.0, "phase": 2.4, "amp": 0.50, "dow_mod": -0.08},
        "drinks": {"period": 4.0, "phase": 0.7, "amp": 0.42, "dow_mod": 0.18},
        "home":   {"period": 7.0, "phase": 3.1, "amp": 0.35, "dow_mod": 0.10},
    }
    cfg = profiles.get(item_id, {"period": 6.0, "phase": 0.0, "amp": 0.35, "dow_mod": 0.0})

    wave = math.sin((2.0 * math.pi * day / cfg["period"]) + cfg["phase"])
    weekly_pulse = cfg["dow_mod"] * (1.0 if day % 7 in (5, 6) else -0.35)

    pricing_factor = {
        "budget": 1.25,
        "standard": 1.00,
        "premium": 0.78,
    }.get(pricing, 1.00)

    raw_mult = 1.0 + (cfg["amp"] * wave) + weekly_pulse
    return round(max(0.35, raw_mult * pricing_factor), 2)
