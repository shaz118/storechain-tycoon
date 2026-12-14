
import copy
import random
import uuid

PRICING_MULTIPLIERS = {
    "budget": {"price": 0.85, "demand": 1.35},
    "standard": {"price": 1.00, "demand": 1.00},
    "premium": {"price": 1.25, "demand": 0.72},
}

LENDERS = {
    "metro": {"name": "Metro Community Bank", "rate": 0.012, "max_amount": 25000, "min_rep": 0},
    "apex": {"name": "Apex Commercial Capital", "rate": 0.025, "max_amount": 75000, "min_rep": 45},
    "shadow": {"name": "Vanguard Private Equity", "rate": 0.048, "max_amount": 200000, "min_rep": 0},
}

UPGRADE_COSTS = {
    "staff": {"base": 1200, "scale": 1.55, "max": 10},
    "shelves": {"base": 1500, "scale": 1.50, "max": 10},
    "backroom": {"base": 1800, "scale": 1.50, "max": 10},
}

RANDOM_EVENTS = [
    {"title": "Weekend Street Festival", "desc": "Foot traffic surges nearby (+35% demand today).", "demand_mod": 1.35, "cash_delta": 0},
    {"title": "Supplier Rebate", "desc": "Bulk loyalty bonus credited to your account (+$650).", "demand_mod": 1.0, "cash_delta": 650},
    {"title": "Rainy Weather", "desc": "Fewer walk-in shoppers today (-20% demand).", "demand_mod": 0.80, "cash_delta": 0},
    {"title": "Local Influencer Shoutout", "desc": "Store trending locally (+25% demand, +2 reputation).", "demand_mod": 1.25, "cash_delta": 0, "rep_delta": 2},
    {"title": "Refrigeration Maintenance", "desc": "Emergency repair bill deducted (-$420).", "demand_mod": 1.0, "cash_delta": -420},
]


def create_initial_state() -> dict:
    return {
        "day": 1,
        "cash": 12500.0,
        "reputation": 62,
        "activeStoreId": "store-1",
        "stores": [
            {
                "id": "store-1",
                "name": "Downtown Flagship",
                "isOpen": True,
                "pricing": "standard",
                "adBoostDays": 0,
                "upgrades": {"staff": 1, "shelves": 1, "backroom": 1},
                "backroom": [
                    {"id": "coffee", "name": "Artisan Coffee", "qty": 45, "unitCost": 8.0, "retailPrice": 15.0},
                    {"id": "snacks", "name": "Organic Snacks", "qty": 60, "unitCost": 4.0, "retailPrice": 8.5},
                    {"id": "tech", "name": "Gadget Accessories", "qty": 20, "unitCost": 18.0, "retailPrice": 34.0},
                    {"id": "drinks", "name": "Craft Sodas", "qty": 50, "unitCost": 3.0, "retailPrice": 6.5},
                ],
                "shelves": [
                    {"id": "coffee", "name": "Artisan Coffee", "qty": 22, "unitCost": 8.0, "retailPrice": 15.0},
                    {"id": "snacks", "name": "Organic Snacks", "qty": 30, "unitCost": 4.0, "retailPrice": 8.5},
                    {"id": "tech", "name": "Gadget Accessories", "qty": 10, "unitCost": 18.0, "retailPrice": 34.0},
                    {"id": "drinks", "name": "Craft Sodas", "qty": 25, "unitCost": 3.0, "retailPrice": 6.5},
                ],
            }
        ],
        "loans": [
            {
                "id": "loan-init",
                "lender": "Metro Community Bank",
                "principal": 5000.0,
                "remaining": 5000.0,
                "dailyRate": 0.012,
                "dayTaken": 1,
            }
        ],
        "market": [
            {"id": "coffee", "name": "Artisan Coffee", "wholesale": 8.0, "retail": 15.0, "trend": 0.0},
            {"id": "snacks", "name": "Organic Snacks", "wholesale": 4.0, "retail": 8.5, "trend": 0.0},
            {"id": "tech", "name": "Gadget Accessories", "wholesale": 18.0, "retail": 34.0, "trend": 0.0},
            {"id": "drinks", "name": "Craft Sodas", "wholesale": 3.0, "retail": 6.5, "trend": 0.0},
        ],
        "history": {
            "revenue": [820, 940, 890, 1120, 1050, 1280, 1340],
            "profit": [310, 380, 340, 490, 420, 560, 610],
            "customers": [58, 64, 61, 75, 70, 84, 89],
            "cash": [10800, 11180, 11520, 12010, 12430, 12990, 12500],
            "netWorth": [14200, 14650, 15010, 15600, 16120, 16800, 17450],
        },
        "events": [
            {"day": 1, "title": "Grand Opening", "desc": "Your first branch is live. Stock shelves and manage cash flow!"}
        ],
    }


def _get_store(state: dict, store_id: str | None = None) -> dict:
    target = store_id or state["activeStoreId"]
    for s in state["stores"]:
        if s["id"] == target:
            return s
    raise ValueError("Store not found")


def compute_total_assets(state: dict) -> float:
    inventory_val = 0.0
    upgrade_val = 0.0
    for s in state["stores"]:
        for item in s["backroom"]:
            inventory_val += item["qty"] * item["unitCost"]
        for item in s["shelves"]:
            inventory_val += item["qty"] * item["unitCost"]
        upgrade_val += (
            s["upgrades"]["staff"] * 900
            + s["upgrades"]["shelves"] * 1100
            + s["upgrades"]["backroom"] * 1300
        )
    store_equity = len(state["stores"]) * 8000.0
    return round(state["cash"] + inventory_val + upgrade_val + store_equity, 2)


def compute_total_debt(state: dict) -> float:
    return round(sum(l["remaining"] for l in state["loans"]), 2)


def apply_action(state: dict, action: str, payload: dict) -> dict:
    s = copy.deepcopy(state)

    if action == "reset_game":
        return create_initial_state()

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
        store["isOpen"] = not store["isOpen"]

    elif action == "set_pricing":
        store = _get_store(s, payload.get("storeId"))
        tier = payload.get("pricing")
        if tier not in PRICING_MULTIPLIERS:
            raise ValueError("Invalid pricing tier")
        store["pricing"] = tier

    elif action == "open_branch":
        cost = 10000.0 * len(s["stores"])
        if s["cash"] < cost:
            raise ValueError(f"Need ${cost:,.0f} cash to open a new branch")
        name = str(payload.get("name", "")).strip()[:32] or f"Branch #{len(s['stores']) + 1}"
        s["cash"] = round(s["cash"] - cost, 2)
        new_id = f"store-{uuid.uuid4().hex[:6]}"
        s["stores"].append({
            "id": new_id,
            "name": name,
            "isOpen": True,
            "pricing": "standard",
            "adBoostDays": 0,
            "upgrades": {"staff": 1, "shelves": 1, "backroom": 1},
            "backroom": [
                {"id": m["id"], "name": m["name"], "qty": 20, "unitCost": m["wholesale"], "retailPrice": m["retail"]}
                for m in s["market"]
            ],
            "shelves": [
                {"id": m["id"], "name": m["name"], "qty": 15, "unitCost": m["wholesale"], "retailPrice": m["retail"]}
                for m in s["market"]
            ],
        })
        s["activeStoreId"] = new_id
        s["events"].insert(0, {"day": s["day"], "title": "New Branch Opened", "desc": f"{name} opened for -${cost:,.0f}."})

    elif action == "buy_wholesale":
        store = _get_store(s, payload.get("storeId"))
        item_id = payload.get("itemId")
        qty = int(payload.get("qty", 10))
        if qty <= 0:
            raise ValueError("Quantity must be positive")
        market_item = next((m for m in s["market"] if m["id"] == item_id), None)
        if not market_item:
            raise ValueError("Item not found in market")

        max_backroom = store["upgrades"]["backroom"] * 250
        current_backroom = sum(i["qty"] for i in store["backroom"])
        if current_backroom + qty > max_backroom:
            raise ValueError(f"Backroom full (capacity {max_backroom} units)")

        total_cost = round(market_item["wholesale"] * qty, 2)
        if s["cash"] < total_cost:
            raise ValueError("Insufficient cash in hand")

        s["cash"] = round(s["cash"] - total_cost, 2)
        br_item = next(i for i in store["backroom"] if i["id"] == item_id)
        old_val = br_item["qty"] * br_item["unitCost"]
        br_item["qty"] += qty
        br_item["unitCost"] = round((old_val + total_cost) / br_item["qty"], 2)

    elif action == "restock_shelves":
        store = _get_store(s, payload.get("storeId"))
        item_id = payload.get("itemId")  # None means restock all items
        max_shelf_per_item = store["upgrades"]["shelves"] * 45

        for br_item in store["backroom"]:
            if item_id and br_item["id"] != item_id:
                continue
            sh_item = next(i for i in store["shelves"] if i["id"] == br_item["id"])
            space = max(0, max_shelf_per_item - sh_item["qty"])
            move = min(space, br_item["qty"])
            if move > 0:
                br_item["qty"] -= move
                sh_item["qty"] += move
                sh_item["unitCost"] = br_item["unitCost"]

    elif action == "upgrade_store":
        store = _get_store(s, payload.get("storeId"))
        up_type = payload.get("upgradeType")
        if up_type not in UPGRADE_COSTS:
            raise ValueError("Invalid upgrade type")
        cfg = UPGRADE_COSTS[up_type]
        lvl = store["upgrades"][up_type]
        if lvl >= cfg["max"]:
            raise ValueError("Upgrade already at max level")
        cost = round(cfg["base"] * (cfg["scale"] ** (lvl - 1)), 2)
        if s["cash"] < cost:
            raise ValueError("Insufficient cash for upgrade")
        s["cash"] = round(s["cash"] - cost, 2)
        store["upgrades"][up_type] = lvl + 1

    elif action == "run_ad":
        store = _get_store(s, payload.get("storeId"))
        cost = 500.0
        if s["cash"] < cost:
            raise ValueError("Need $500 for an Ad Blitz")
        s["cash"] = round(s["cash"] - cost, 2)
        store["adBoostDays"] = store.get("adBoostDays", 0) + 3
        s["events"].insert(0, {"day": s["day"], "title": "Ad Campaign Launched", "desc": f"{store['name']} boosted for 3 days."})

    elif action == "take_loan":
        lender_key = payload.get("lenderKey")
        amount = float(payload.get("amount", 0))
        if lender_key not in LENDERS:
            raise ValueError("Unknown lender")
        lender = LENDERS[lender_key]
        if s["reputation"] < lender["min_rep"]:
            raise ValueError(f"Requires reputation {lender['min_rep']}+")
        if amount < 500 or amount > lender["max_amount"]:
            raise ValueError(f"Loan must be between $500 and ${lender['max_amount']:,.0f}")

        s["cash"] = round(s["cash"] + amount, 2)
        s["loans"].append({
            "id": f"loan-{uuid.uuid4().hex[:6]}",
            "lender": lender["name"],
            "principal": amount,
            "remaining": amount,
            "dailyRate": lender["rate"],
            "dayTaken": s["day"],
        })
        s["events"].insert(0, {"day": s["day"], "title": "Loan Approved", "desc": f"Borrowed ${amount:,.0f} from {lender['name']}."})

    elif action == "repay_loan":
        loan_id = payload.get("loanId")
        amount = float(payload.get("amount", 0))
        if amount <= 0:
            raise ValueError("Repayment must be positive")
        if s["cash"] < amount:
            raise ValueError("Insufficient cash")

        if loan_id:
            loan = next((l for l in s["loans"] if l["id"] == loan_id), None)
            if not loan:
                raise ValueError("Loan not found")
            pay = min(amount, loan["remaining"], s["cash"])
            loan["remaining"] = round(loan["remaining"] - pay, 2)
            s["cash"] = round(s["cash"] - pay, 2)
        else:
            # Pay across loans starting with highest interest rate
            remaining_pay = min(amount, s["cash"])
            for loan in sorted(s["loans"], key=lambda x: x["dailyRate"], reverse=True):
                if remaining_pay <= 0:
                    break
                pay = min(remaining_pay, loan["remaining"])
                loan["remaining"] = round(loan["remaining"] - pay, 2)
                s["cash"] = round(s["cash"] - pay, 2)
                remaining_pay = round(remaining_pay - pay, 2)

        s["loans"] = [l for l in s["loans"] if l["remaining"] > 0.01]

    elif action == "next_day":
        s = _simulate_day(s)

    else:
        raise ValueError(f"Unknown action: {action}")

    return s


def _simulate_day(s: dict) -> dict:
    s["day"] += 1
    day_revenue = 0.0
    day_cogs = 0.0
    day_operating = 0.0
    day_customers = 0

    # Random daily event (35% chance)
    demand_event_mod = 1.0
    if random.random() < 0.35:
        ev = random.choice(RANDOM_EVENTS)
        demand_event_mod = ev["demand_mod"]
        s["cash"] = round(s["cash"] + ev["cash_delta"], 2)
        s["reputation"] = max(0, min(100, s["reputation"] + ev.get("rep_delta", 0)))
        s["events"].insert(0, {"day": s["day"], "title": ev["title"], "desc": ev["desc"]})

    # Simulate each store
    for store in s["stores"]:
        staff_lvl = store["upgrades"]["staff"]
        # Fixed daily overhead (utilities + base payroll)
        overhead = 120.0 + (staff_lvl * 65.0)
        day_operating += overhead

        if not store["isOpen"]:
            continue

        pricing_cfg = PRICING_MULTIPLIERS[store["pricing"]]
        ad_mod = 1.30 if store.get("adBoostDays", 0) > 0 else 1.0
        if store.get("adBoostDays", 0) > 0:
            store["adBoostDays"] -= 1

        rep_mod = 0.65 + (s["reputation"] / 100.0) * 0.75
        staff_cap_mod = 0.85 + (staff_lvl * 0.15)
        base_foot_traffic = int(
            random.randint(48, 72) * pricing_cfg["demand"] * ad_mod * rep_mod * staff_cap_mod * demand_event_mod
        )
        day_customers += base_foot_traffic

        stockouts = 0
        for sh_item in store["shelves"]:
            wanted = max(1, int(base_foot_traffic * random.uniform(0.22, 0.38)))
            sold = min(sh_item["qty"], wanted)
            if sold < wanted:
                stockouts += 1
            sh_item["qty"] -= sold
            sale_price = round(sh_item["retailPrice"] * pricing_cfg["price"], 2)
            day_revenue += sold * sale_price
            day_cogs += sold * sh_item["unitCost"]

        # Reputation shifts based on stock availability
        if stockouts == 0:
            s["reputation"] = min(100, s["reputation"] + 1)
        elif stockouts >= 2:
            s["reputation"] = max(5, s["reputation"] - 1)

    # Accrue daily loan interest
    interest_cost = 0.0
    for loan in s["loans"]:
        interest = round(loan["remaining"] * loan["dailyRate"], 2)
        loan["remaining"] = round(loan["remaining"] + interest, 2)
        interest_cost += interest

    day_revenue = round(day_revenue, 2)
    day_profit = round(day_revenue - day_cogs - day_operating - interest_cost, 2)
    s["cash"] = round(s["cash"] + day_revenue - day_operating, 2)

    # Update market wholesale prices with gentle mean reversion
    for m in s["market"]:
        pct_change = random.uniform(-0.08, 0.08)
        new_price = round(max(1.5, m["wholesale"] * (1 + pct_change)), 2)
        m["trend"] = round(((new_price - m["wholesale"]) / m["wholesale"]) * 100, 1)
        m["wholesale"] = new_price

    # Append to 14-point chart history
    net_worth = round(compute_total_assets(s) - compute_total_debt(s), 2)
    for key, val in [
        ("revenue", day_revenue),
        ("profit", day_profit),
        ("customers", day_customers),
        ("cash", s["cash"]),
        ("netWorth", net_worth),
    ]:
        s["history"][key].append(val)
        if len(s["history"][key]) > 14:
            s["history"][key] = s["history"][key][-14:]

    s["events"] = s["events"][:20]
    return s
