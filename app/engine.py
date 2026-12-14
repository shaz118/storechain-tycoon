import copy
import random
import uuid

PRICING_MULTIPLIERS = {
    "budget": {"price": 0.85, "demand": 1.35},
    "standard": {"price": 1.00, "demand": 1.00},
    "premium": {"price": 1.25, "demand": 0.72},
}

LENDER_PROFILES = {
    "metro": {
        "id": "metro",
        "name": "Metro Community Bank",
        "profile": "Low-rate starter credit for new entrepreneurs building initial capital.",
        "riskTier": "Conservative",
        "dailyRate": 0.010,
        "minAmount": 500,
        "maxAmount": 20000,
        "minRep": 0,
    },
    "apex": {
        "id": "apex",
        "name": "Apex Commercial Capital",
        "profile": "Growth credit line for scaling inventory and multi-branch rollouts.",
        "riskTier": "Moderate",
        "dailyRate": 0.022,
        "minAmount": 2000,
        "maxAmount": 75000,
        "minRep": 50,
    },
    "vanguard": {
        "id": "vanguard",
        "name": "Vanguard Venture Credit",
        "profile": "High-limit rapid capital at steep daily interest for aggressive expansion.",
        "riskTier": "High Yield / High Risk",
        "dailyRate": 0.045,
        "minAmount": 5000,
        "maxAmount": 200000,
        "minRep": 40,
    },
}

ITEM_CATALOG = [
    {"id": "coffee", "name": "Artisan Coffee", "category": "Beverages", "baseWholesale": 8.0, "baseRetail": 15.0},
    {"id": "snacks", "name": "Organic Snacks", "category": "Grocery", "baseWholesale": 4.0, "baseRetail": 8.5},
    {"id": "tech", "name": "Gadget Accessories", "category": "Electronics", "baseWholesale": 18.0, "baseRetail": 34.0},
    {"id": "drinks", "name": "Craft Sodas", "category": "Beverages", "baseWholesale": 3.0, "baseRetail": 6.5},
    {"id": "home", "name": "Home Essentials", "category": "Household", "baseWholesale": 11.0, "baseRetail": 21.0},
]

UPGRADE_COSTS = {
    "staff": {"base": 1200, "scale": 1.55, "max": 10},
    "shelves": {"base": 1500, "scale": 1.50, "max": 10},
    "backroom": {"base": 1800, "scale": 1.50, "max": 10},
}

RANDOM_EVENTS = [
    {"title": "Weekend Street Festival", "desc": "Foot traffic surges (+35% demand today).", "demand_mod": 1.35, "cash_delta": 0, "rep_delta": 1},
    {"title": "Supplier Rebate", "desc": "Bulk loyalty bonus credited (+$450).", "demand_mod": 1.0, "cash_delta": 450, "rep_delta": 0},
    {"title": "Rainy Weather", "desc": "Fewer walk-in shoppers today (-20% demand).", "demand_mod": 0.80, "cash_delta": 0, "rep_delta": 0},
    {"title": "Local Buzz", "desc": "Word-of-mouth lifts demand (+20% demand, +2 reputation).", "demand_mod": 1.20, "cash_delta": 0, "rep_delta": 2},
    {"title": "Utility Surcharge", "desc": "Grid maintenance fee deducted (-$250).", "demand_mod": 1.0, "cash_delta": -250, "rep_delta": 0},
]


def _fresh_market() -> list[dict]:
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "category": item["category"],
            "wholesale": item["baseWholesale"],
            "retail": item["baseRetail"],
            "trend": 0.0,
        }
        for item in ITEM_CATALOG
    ]


def _blank_store_inventory(market: list[dict], key_name: str) -> list[dict]:
    if key_name == "backroom":
        return [
            {"id": m["id"], "name": m["name"], "qty": 0, "unitCost": m["wholesale"], "retailPrice": m["retail"]}
            for m in market
        ]
    return [
        {"id": m["id"], "name": m["name"], "qty": 0, "unitCost": m["wholesale"], "retailPrice": m["retail"]}
        for m in market
    ]


def create_initial_state() -> dict:
    market = _fresh_market()
    return {
        "day": 1,
        "cash": 0.0,
        "reputation": 50,
        "activeStoreId": None,
        "stores": [],
        "loans": [],
        "market": market,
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
                "title": "Blank Slate Started",
                "desc": "You have $0 cash and 0 stores. Borrow from a Money Lender to get started, then buy a store and stock items.",
            }
        ],
    }


def get_new_store_cost(existing_store_count: int) -> float:
    # First store costs $5,000; each additional store scales up
    return round(5000.0 * (1.4 ** existing_store_count), 2)


def _get_store(state: dict, store_id: str | None = None) -> dict:
    target = store_id or state.get("activeStoreId")
    for s in state.get("stores", []):
        if s["id"] == target:
            return s
    raise ValueError("No active store selected. Buy or open a store first.")


def compute_total_assets(state: dict) -> float:
    inventory_val = 0.0
    upgrade_val = 0.0
    for s in state.get("stores", []):
        for item in s.get("backroom", []):
            inventory_val += item["qty"] * item["unitCost"]
        for item in s.get("shelves", []):
            inventory_val += item["qty"] * item["unitCost"]
        upgrade_val += (
            s["upgrades"]["staff"] * 900
            + s["upgrades"]["shelves"] * 1100
            + s["upgrades"]["backroom"] * 1300
        )
    store_equity = len(state.get("stores", [])) * 5000.0
    return round(float(state.get("cash", 0.0)) + inventory_val + upgrade_val + store_equity, 2)


def compute_total_debt(state: dict) -> float:
    return round(sum(float(l["remaining"]) for l in state.get("loans", [])), 2)


def apply_action(state: dict, action: str, payload: dict) -> dict:
    s = copy.deepcopy(state)
    s.setdefault("market", _fresh_market())
    s.setdefault("loans", [])
    s.setdefault("stores", [])
    s.setdefault("events", [])

    if action == "reset_game":
        return create_initial_state()

    elif action == "take_loan":
        lender_key = payload.get("lenderKey")
        amount = float(payload.get("amount", 0))
        if lender_key not in LENDER_PROFILES:
            raise ValueError("Unknown money lender")
        lender = LENDER_PROFILES[lender_key]
        if s["reputation"] < lender["minRep"]:
            raise ValueError(f"{lender['name']} requires reputation {lender['minRep']}+")
        if amount < lender["minAmount"] or amount > lender["maxAmount"]:
            raise ValueError(
                f"Loan amount must be between ${lender['minAmount']:,.0f} and ${lender['maxAmount']:,.0f}"
            )

        s["cash"] = round(float(s["cash"]) + amount, 2)
        s["loans"].append({
            "id": f"loan-{uuid.uuid4().hex[:6]}",
            "lenderId": lender["id"],
            "lender": lender["name"],
            "principal": amount,
            "remaining": amount,
            "dailyRate": lender["dailyRate"],
            "dayTaken": s["day"],
        })
        # Update cash history point so chart reflects borrowed funds immediately
        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]
        s["events"].insert(0, {
            "day": s["day"],
            "title": "Loan Funded",
            "desc": f"Borrowed ${amount:,.2f} from {lender['name']} ({lender['dailyRate']*100:.1f}%/day).",
        })

    elif action == "repay_loan":
        loan_id = payload.get("loanId")
        amount = float(payload.get("amount", 0))
        if amount <= 0:
            raise ValueError("Repayment amount must be greater than zero")
        if s["cash"] < amount:
            raise ValueError("Not enough cash in hand to repay that amount")

        if loan_id:
            loan = next((l for l in s["loans"] if l["id"] == loan_id), None)
            if not loan:
                raise ValueError("Loan not found")
            pay = min(amount, float(loan["remaining"]), float(s["cash"]))
            loan["remaining"] = round(float(loan["remaining"]) - pay, 2)
            s["cash"] = round(float(s["cash"]) - pay, 2)
        else:
            remaining_pay = min(amount, float(s["cash"]))
            for loan in sorted(s["loans"], key=lambda x: x["dailyRate"], reverse=True):
                if remaining_pay <= 0:
                    break
                pay = min(remaining_pay, float(loan["remaining"]))
                loan["remaining"] = round(float(loan["remaining"]) - pay, 2)
                s["cash"] = round(float(s["cash"]) - pay, 2)
                remaining_pay = round(remaining_pay - pay, 2)

        s["loans"] = [l for l in s["loans"] if float(l["remaining"]) > 0.01]
        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]

    elif action == "buy_store":
        cost = get_new_store_cost(len(s["stores"]))
        if s["cash"] < cost:
            raise ValueError(f"Need ${cost:,.2f} cash to buy a new store (Current cash: ${s['cash']:,.2f})")
        raw_name = str(payload.get("name", "")).strip()[:32]
        name = raw_name or f"Store #{len(s['stores']) + 1}"
        s["cash"] = round(float(s["cash"]) - cost, 2)
        new_id = f"store-{uuid.uuid4().hex[:6]}"
        new_store = {
            "id": new_id,
            "name": name,
            "isOpen": True,
            "pricing": "standard",
            "adBoostDays": 0,
            "upgrades": {"staff": 1, "shelves": 1, "backroom": 1},
            "backroom": _blank_store_inventory(s["market"], "backroom"),
            "shelves": _blank_store_inventory(s["market"], "shelves"),
        }
        s["stores"].append(new_store)
        s["activeStoreId"] = new_id
        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]
        s["events"].insert(0, {
            "day": s["day"],
            "title": "New Store Acquired",
            "desc": f"Purchased '{name}' for ${cost:,.2f}. Buy wholesale items and stock shelves!",
        })

    elif action == "select_store":
        store_id = payload.get("storeId")
        _get_store(s, store_id)
        s["activeStoreId"] = store_id

    elif action == "rename_store":
        store = _get_store(s, payload.get("storeId"))
        new_name = str(payload.get("name", "")).strip()[:32]
        if not new_name:
            raise ValueError("Store name cannot be empty")
        store["name"] = new_name

    elif action == "toggle_store":
        store = _get_store(s, payload.get("storeId"))
        store["isOpen"] = not bool(store["isOpen"])

    elif action == "set_pricing":
        store = _get_store(s, payload.get("storeId"))
        tier = payload.get("pricing")
        if tier not in PRICING_MULTIPLIERS:
            raise ValueError("Invalid pricing tier")
        store["pricing"] = tier

    elif action == "buy_wholesale":
        store = _get_store(s, payload.get("storeId"))
        item_id = payload.get("itemId")
        qty = int(payload.get("qty", 10))
        if qty <= 0:
            raise ValueError("Quantity must be greater than zero")

        market_item = next((m for m in s["market"] if m["id"] == item_id), None)
        if not market_item:
            raise ValueError("Item not found in wholesale market")

        max_backroom = store["upgrades"]["backroom"] * 250
        current_backroom = sum(i["qty"] for i in store["backroom"])
        if current_backroom + qty > max_backroom:
            raise ValueError(f"Back room capacity is {max_backroom} units ({current_backroom} used)")

        total_cost = round(float(market_item["wholesale"]) * qty, 2)
        if s["cash"] < total_cost:
            raise ValueError(f"Need ${total_cost:,.2f} cash for {qty}x {market_item['name']}")

        s["cash"] = round(float(s["cash"]) - total_cost, 2)
        br_item = next((i for i in store["backroom"] if i["id"] == item_id), None)
        if not br_item:
            br_item = {
                "id": market_item["id"],
                "name": market_item["name"],
                "qty": 0,
                "unitCost": market_item["wholesale"],
                "retailPrice": market_item["retail"],
            }
            store["backroom"].append(br_item)

        old_val = br_item["qty"] * float(br_item["unitCost"])
        br_item["qty"] += qty
        br_item["unitCost"] = round((old_val + total_cost) / br_item["qty"], 2)
        br_item["retailPrice"] = market_item["retail"]

        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]

    elif action == "restock_shelves":
        store = _get_store(s, payload.get("storeId"))
        item_id = payload.get("itemId")
        max_shelf_per_item = store["upgrades"]["shelves"] * 45

        for br_item in store["backroom"]:
            if item_id and br_item["id"] != item_id:
                continue
            sh_item = next((i for i in store["shelves"] if i["id"] == br_item["id"]), None)
            if not sh_item:
                sh_item = {
                    "id": br_item["id"],
                    "name": br_item["name"],
                    "qty": 0,
                    "unitCost": br_item["unitCost"],
                    "retailPrice": br_item["retailPrice"],
                }
                store["shelves"].append(sh_item)

            space = max(0, max_shelf_per_item - sh_item["qty"])
            move = min(space, br_item["qty"])
            if move > 0:
                br_item["qty"] -= move
                sh_item["qty"] += move
                sh_item["unitCost"] = br_item["unitCost"]
                sh_item["retailPrice"] = br_item["retailPrice"]

    elif action == "upgrade_store":
        store = _get_store(s, payload.get("storeId"))
        up_type = payload.get("upgradeType")
        if up_type not in UPGRADE_COSTS:
            raise ValueError("Invalid upgrade type")
        cfg = UPGRADE_COSTS[up_type]
        lvl = store["upgrades"][up_type]
        if lvl >= cfg["max"]:
            raise ValueError("Upgrade already at maximum level")
        cost = round(cfg["base"] * (cfg["scale"] ** (lvl - 1)), 2)
        if s["cash"] < cost:
            raise ValueError(f"Need ${cost:,.2f} cash for this upgrade")
        s["cash"] = round(float(s["cash"]) - cost, 2)
        store["upgrades"][up_type] = lvl + 1
        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]

    elif action == "run_ad":
        store = _get_store(s, payload.get("storeId"))
        cost = 500.0
        if s["cash"] < cost:
            raise ValueError("Need $500.00 cash to run a 3-day Ad Blitz")
        s["cash"] = round(float(s["cash"]) - cost, 2)
        store["adBoostDays"] = store.get("adBoostDays", 0) + 3
        if s["history"]["cash"]:
            s["history"]["cash"][-1] = s["cash"]
        s["events"].insert(0, {
            "day": s["day"],
            "title": "Ad Campaign Active",
            "desc": f"{store['name']} gets +30% foot traffic for 3 days.",
        })

    elif action == "next_day":
        s = _simulate_day(s)

    else:
        raise ValueError(f"Unsupported action: {action}")

    return s


def _simulate_day(s: dict) -> dict:
    completed_day = s["day"]
    s["day"] += 1

    day_revenue = 0.0
    day_cogs = 0.0
    day_operating = 0.0
    day_customers = 0

    demand_event_mod = 1.0
    if len(s["stores"]) > 0 and random.random() < 0.30:
        ev = random.choice(RANDOM_EVENTS)
        demand_event_mod = ev["demand_mod"]
        s["cash"] = round(float(s["cash"]) + ev["cash_delta"], 2)
        s["reputation"] = max(0, min(100, s["reputation"] + ev.get("rep_delta", 0)))
        s["events"].insert(0, {"day": s["day"], "title": ev["title"], "desc": ev["desc"]})

    for store in s["stores"]:
        staff_lvl = store["upgrades"]["staff"]
        overhead = 100.0 + (staff_lvl * 55.0)
        day_operating += overhead

        if not store["isOpen"]:
            continue

        pricing_cfg = PRICING_MULTIPLIERS[store["pricing"]]
        ad_mod = 1.30 if store.get("adBoostDays", 0) > 0 else 1.0
        if store.get("adBoostDays", 0) > 0:
            store["adBoostDays"] -= 1

        rep_mod = 0.65 + (s["reputation"] / 100.0) * 0.75
        staff_cap_mod = 0.85 + (staff_lvl * 0.15)
        foot_traffic = int(
            random.randint(35, 60) * pricing_cfg["demand"] * ad_mod * rep_mod * staff_cap_mod * demand_event_mod
        )
        day_customers += foot_traffic

        stockouts = 0
        for sh_item in store["shelves"]:
            if sh_item["qty"] <= 0:
                continue
            wanted = max(1, int(foot_traffic * random.uniform(0.18, 0.34)))
            sold = min(sh_item["qty"], wanted)
            if sold < wanted:
                stockouts += 1
            sh_item["qty"] -= sold
            sale_price = round(float(sh_item["retailPrice"]) * pricing_cfg["price"], 2)
            day_revenue += sold * sale_price
            day_cogs += sold * float(sh_item["unitCost"])

        if stockouts == 0:
            s["reputation"] = min(100, s["reputation"] + 1)
        elif stockouts >= 2:
            s["reputation"] = max(5, s["reputation"] - 1)

    interest_cost = 0.0
    for loan in s["loans"]:
        interest = round(float(loan["remaining"]) * float(loan["dailyRate"]), 2)
        loan["remaining"] = round(float(loan["remaining"]) + interest, 2)
        interest_cost += interest

    day_revenue = round(day_revenue, 2)
    day_cogs = round(day_cogs, 2)
    day_operating = round(day_operating, 2)
    interest_cost = round(interest_cost, 2)

    # End-of-day profit accounts for sales revenue minus COGS, store overhead, and loan interest
    day_net_profit = round(day_revenue - day_cogs - day_operating - interest_cost, 2)
    # Cash in hand changes by sales collected minus store operating costs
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

    if len(s["stores"]) == 0:
        s["events"].insert(0, {
            "day": s["day"],
            "title": f"Day {completed_day} Summary",
            "desc": f"No stores operating. Loan interest: -${interest_cost:,.2f}. Cash: ${s['cash']:,.2f}.",
        })
    else:
        s["events"].insert(0, {
            "day": s["day"],
            "title": f"Day {completed_day} Closing Report",
            "desc": (
                f"Rev ${day_revenue:,.2f} • COGS -${day_cogs:,.2f} • Ops -${day_operating:,.2f} "
                f"• Interest -${interest_cost:,.2f} • Net Profit: ${day_net_profit:,.2f}"
            ),
        })

    # Fluctuate wholesale market prices daily
    for m in s["market"]:
        pct_change = random.uniform(-0.08, 0.08)
        new_price = round(max(1.5, float(m["wholesale"]) * (1 + pct_change)), 2)
        m["trend"] = round(((new_price - float(m["wholesale"])) / float(m["wholesale"])) * 100, 1)
        m["wholesale"] = new_price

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
