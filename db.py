import hashlib
import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "nectar.db")
HISTORY_JSON_PATH = os.path.join(DATA_DIR, "history.json")
FOUNDING_MEMBER_GRANT = 100.0


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_conn() -> sqlite3.Connection:
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_column(cur: sqlite3.Cursor, table: str, column: str, definition: str) -> None:
    cols = [r["name"] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()]
    if column not in cols:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS protocol_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            wallet_balance REAL NOT NULL DEFAULT 0,
            total_supply REAL NOT NULL DEFAULT 10000000,
            total_burned REAL NOT NULL DEFAULT 14250,
            treasury_balance REAL NOT NULL DEFAULT 14250,
            nctr_price_gbp REAL NOT NULL DEFAULT 0.10,
            total_profit_claimed REAL NOT NULL DEFAULT 0,
            total_cashed_out_gbp REAL NOT NULL DEFAULT 0,
            wallet_address TEXT NOT NULL DEFAULT 'NCTR...7f9a (Embedded)',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            wallet_address TEXT NOT NULL,
            wallet_balance REAL NOT NULL DEFAULT 100,
            total_profit_claimed REAL NOT NULL DEFAULT 0,
            total_cashed_out_gbp REAL NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS user_votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            target_type TEXT NOT NULL,
            target_id INTEGER NOT NULL,
            support INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, target_type, target_id)
        );

        CREATE TABLE IF NOT EXISTS vaults (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT UNIQUE NOT NULL,
            category TEXT NOT NULL,
            name TEXT NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            cost_nctr REAL NOT NULL,
            target_nctr REAL NOT NULL,
            funded_nctr REAL NOT NULL DEFAULT 0,
            impact_metric TEXT NOT NULL,
            est_apy REAL NOT NULL DEFAULT 8.5,
            yield_source TEXT NOT NULL DEFAULT 'Verified green credit sales & protocol revenue share',
            vegan_score INTEGER NOT NULL DEFAULT 98,
            pollinator_score INTEGER NOT NULL DEFAULT 97,
            planet_score INTEGER NOT NULL DEFAULT 95,
            source_audit_id INTEGER,
            pool_type TEXT NOT NULL DEFAULT 'PARTNER',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS positions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL DEFAULT 0,
            vault_id INTEGER NOT NULL,
            vault_name TEXT NOT NULL,
            category TEXT NOT NULL,
            staked_nctr REAL NOT NULL,
            est_apy REAL NOT NULL,
            accrued_yield_nctr REAL NOT NULL DEFAULT 0,
            days_elapsed INTEGER NOT NULL DEFAULT 0,
            cert_code TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL DEFAULT 0,
            project_name TEXT NOT NULL,
            description TEXT NOT NULL,
            verdict TEXT NOT NULL,
            vegan_score INTEGER NOT NULL,
            pollinator_score INTEGER NOT NULL,
            planet_impact_score INTEGER NOT NULL,
            summary TEXT NOT NULL,
            red_flags TEXT NOT NULL,
            engine TEXT NOT NULL,
            cost_nctr REAL NOT NULL DEFAULT 25,
            promoted_vault_id INTEGER,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS certificates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL DEFAULT 0,
            cert_code TEXT UNIQUE NOT NULL,
            tx_hash TEXT NOT NULL,
            vault_id INTEGER NOT NULL,
            vault_name TEXT NOT NULL,
            category TEXT NOT NULL,
            amount_nctr REAL NOT NULL,
            burned_nctr REAL NOT NULL,
            treasury_nctr REAL NOT NULL,
            impact_metric TEXT NOT NULL,
            wallet_address TEXT NOT NULL,
            file_url TEXT NOT NULL,
            file_path TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS proposals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            recipient TEXT NOT NULL,
            description TEXT NOT NULL,
            requested_nctr REAL NOT NULL,
            votes_for INTEGER NOT NULL DEFAULT 0,
            votes_against INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL DEFAULT 0,
            tx_hash TEXT NOT NULL,
            tx_type TEXT NOT NULL,
            title TEXT NOT NULL,
            amount_nctr REAL NOT NULL,
            burned_nctr REAL NOT NULL DEFAULT 0,
            treasury_nctr REAL NOT NULL DEFAULT 0,
            metadata TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS verification_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            audit_id INTEGER,
            project_name TEXT NOT NULL,
            category TEXT NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            cost_nctr REAL NOT NULL DEFAULT 100,
            est_apy REAL NOT NULL DEFAULT 9.2,
            impact_metric TEXT NOT NULL,
            vegan_score INTEGER NOT NULL DEFAULT 95,
            pollinator_score INTEGER NOT NULL DEFAULT 95,
            planet_score INTEGER NOT NULL DEFAULT 92,
            votes_for INTEGER NOT NULL DEFAULT 0,
            votes_against INTEGER NOT NULL DEFAULT 0,
            quorum_required INTEGER NOT NULL DEFAULT 3,
            status TEXT NOT NULL DEFAULT 'PENDING',
            graduated_vault_id INTEGER,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS verification_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            queue_id INTEGER NOT NULL,
            voter_wallet TEXT NOT NULL,
            support INTEGER NOT NULL,
            field_note TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )

    # Non-destructive migrations for existing databases
    _ensure_column(cur, "protocol_state", "total_profit_claimed", "REAL NOT NULL DEFAULT 0")
    _ensure_column(cur, "protocol_state", "total_cashed_out_gbp", "REAL NOT NULL DEFAULT 0")
    _ensure_column(cur, "protocol_state", "ops_treasury_balance", "REAL NOT NULL DEFAULT 7125")
    _ensure_column(cur, "protocol_state", "ops_withdrawn_nctr", "REAL NOT NULL DEFAULT 0")
    _ensure_column(cur, "protocol_state", "ops_withdrawn_gbp", "REAL NOT NULL DEFAULT 0")
    _ensure_column(cur, "vaults", "est_apy", "REAL NOT NULL DEFAULT 8.5")
    _ensure_column(cur, "vaults", "yield_source", "TEXT NOT NULL DEFAULT 'Verified green credit sales & protocol revenue share'")
    _ensure_column(cur, "vaults", "pool_type", "TEXT NOT NULL DEFAULT 'PARTNER'")
    _ensure_column(cur, "positions", "user_id", "INTEGER NOT NULL DEFAULT 0")
    _ensure_column(cur, "certificates", "user_id", "INTEGER NOT NULL DEFAULT 0")
    _ensure_column(cur, "audits", "user_id", "INTEGER NOT NULL DEFAULT 0")
    _ensure_column(cur, "transactions", "user_id", "INTEGER NOT NULL DEFAULT 0")
    _ensure_column(cur, "transactions", "ops_nctr", "REAL NOT NULL DEFAULT 0")

    now = utc_now()
    cur.execute("SELECT COUNT(*) FROM protocol_state")
    if cur.fetchone()[0] == 0:
        cur.execute(
            """
            INSERT INTO protocol_state (
                id, wallet_balance, total_supply, total_burned,
                treasury_balance, nctr_price_gbp, total_profit_claimed,
                total_cashed_out_gbp, wallet_address, updated_at
            ) VALUES (1, 0, 10000000, 14250, 14250, 0.10, 0, 0, 'NCTR...7f9a (Embedded)', ?)
            """,
            (now,),
        )

    cur.execute("SELECT COUNT(*) FROM vaults")
    if cur.fetchone()[0] == 0:
        seed_vaults = [
            (
                "kent-wild-bee-clover",
                "POLLINATOR HABITAT",
                "Kent Wild Bee & Clover Sanctuary",
                "Kent, United Kingdom",
                "100% pesticide-free native wildflower corridor supporting solitary bees, bumblebees, and natural honeybee foraging with zero commercial exploitation.",
                100,
                5000,
                2100,
                "25 m² pesticide-free native wildflower habitat protected",
                7.2,
                "UK Biodiversity Net Gain (BNG) credit sales to eco-brands + protocol fee rewards",
                100,
                99,
                94,
                None,
                "PARTNER",
                now,
            ),
            (
                "agrivoltaic-solar-grid",
                "CLEAN ENERGY RWA",
                "Community Agrivoltaic Solar Micro-Grid",
                "Somerset, United Kingdom",
                "Elevated bifacial solar arrays shading regenerative vegan berry and legume crops—zero animal grazing, zero synthetic herbicides, 100% clean power.",
                150,
                12000,
                6450,
                "120 kWh verified clean solar power + shaded vegan cropland",
                11.4,
                "Wholesale clean electricity export revenue & Renewable Energy Certificates (RECs)",
                99,
                96,
                98,
                None,
                "PARTNER",
                now,
            ),
            (
                "norfolk-oat-hemp-transition",
                "VEGAN AGRICULTURE",
                "Norfolk Regenerative Oat & Hemp Transition",
                "Norfolk, United Kingdom",
                "Forward-financing a 40-hectare farm transition to stock-free organic oats, heritage pulses, and carbon-sequestering hemp with pollinator hedgerows.",
                200,
                10000,
                3800,
                "80 kg CO₂e sequestered + 40 m² stock-free vegan soil restored",
                9.6,
                "Organic plant-based harvest off-take agreements + verified soil carbon credits",
                100,
                97,
                96,
                None,
                "PARTNER",
                now,
            ),
        ]
        cur.executemany(
            """
            INSERT INTO vaults (
                slug, category, name, location, description, cost_nctr,
                target_nctr, funded_nctr, impact_metric, est_apy, yield_source,
                vegan_score, pollinator_score, planet_score, source_audit_id, pool_type, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            seed_vaults,
        )

    autonomous_pools = [
        (
            "nectar-genesis-fee-pool",
            "AUTONOMOUS PROTOCOL POOL",
            "NECTAR Genesis Fee-Share Pool (Day-1 Ready)",
            "On-Chain Protocol • No Partner Needed",
            "Works from Day 1 with zero registered companies. Stake $NCTR directly into the protocol to earn a continuous share of swap, audit, and eco-credit settlement fees.",
            50,
            25000,
            8400,
            "Direct protocol fee yield + 50% deflationary $NCTR supply burn",
            8.4,
            "Protocol swap, AI audit, and settlement fee revenue share (zero external dependency)",
            100,
            100,
            95,
            None,
            "AUTONOMOUS",
            now,
        ),
        (
            "open-registry-solar-pollinator",
            "OPEN REGISTRY RWA",
            "Open-Market Solar & Pollinator Credit Basket",
            "Global Open Registries • No Signup Needed",
            "Automatically purchases publicly verified Renewable Energy Certificates (RECs) and open-registry pollinator biodiversity units—no company onboarding required.",
            100,
            15000,
            5200,
            "Verified open-registry clean MWh + pesticide-free biodiversity units",
            9.1,
            "Publicly traded Renewable Energy Certificates (RECs) & open biodiversity credit markets",
            100,
            98,
            97,
            None,
            "AUTONOMOUS",
            now,
        ),
    ]
    for pool in autonomous_pools:
        if cur.execute("SELECT COUNT(*) FROM vaults WHERE slug = ?", (pool[0],)).fetchone()[0] == 0:
            cur.execute(
                """
                INSERT INTO vaults (
                    slug, category, name, location, description, cost_nctr,
                    target_nctr, funded_nctr, impact_metric, est_apy, yield_source,
                    vegan_score, pollinator_score, planet_score, source_audit_id, pool_type, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                pool,
            )

    if cur.execute("SELECT COUNT(*) FROM proposals").fetchone()[0] == 0:
        seed_proposals = [
            (
                "Grant #01: Urban Rooftop Wildflower Corridors (London)",
                "London Pollinator Network",
                "Fund 12 pesticide-free native wildflower rooftops across East London to create continuous nectar bridges for solitary bees.",
                3500,
                42,
                3,
                "ACTIVE",
                now,
            ),
            (
                "Grant #02: Open-Source Neonicotinoid Soil Test Kits",
                "BeeSafe Citizen Science Lab",
                "Distribute 200 free pesticide residue soil-testing kits to community allotments and transitioning vegan farms.",
                2200,
                31,
                2,
                "ACTIVE",
                now,
            ),
            (
                "Grant #03: Solar-Powered Drip Irrigation for Stock-Free Market Garden",
                "Bristol Plant-Based Co-op",
                "Replace diesel water pumps with zero-emission solar irrigation on a 100% vegan organic vegetable cooperative.",
                4800,
                27,
                5,
                "ACTIVE",
                now,
            ),
        ]
        cur.executemany(
            """
            INSERT INTO proposals (
                title, recipient, description, requested_nctr,
                votes_for, votes_against, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            seed_proposals,
        )

    if cur.execute("SELECT COUNT(*) FROM verification_queue").fetchone()[0] == 0:
        cur.execute(
            """
            INSERT INTO verification_queue (
                audit_id, project_name, category, location, description,
                cost_nctr, est_apy, impact_metric, vegan_score, pollinator_score,
                planet_score, votes_for, votes_against, quorum_required, status, created_at
            ) VALUES (
                NULL,
                'Cotswold Clover & Oat Collective',
                'VEGAN AGRICULTURE',
                'Gloucestershire, United Kingdom',
                'Passed Gemini AI Stage-1 pre-screen: 100% stock-free organic oat & lupin farm with solar grain drying and 12 acres of wildflower bee strips. Awaiting final community ground-truth verification.',
                100, 9.4, '35 m² pesticide-free organic oat & wildflower habitat',
                98, 97, 94, 2, 0, 3, 'PENDING', ?
            )
            """,
            (now,),
        )
        seed_qid = cur.lastrowid
        cur.execute(
            """
            INSERT INTO verification_notes (queue_id, voter_wallet, support, field_note, created_at)
            VALUES (?, 'NCTR...4a2c', 1, 'Visited their farm open day last month — confirmed zero livestock, zero chemical sprays, and thriving wild bumblebee strips along every field.', ?)
            """,
            (seed_qid, now),
        )

    conn.commit()
    conn.close()
    sync_history_json()


def make_tx_hash(seed_str: str) -> str:
    raw = f"{seed_str}:{utc_now()}:{os.urandom(8).hex()}"
    return "0x" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _safe_user(row) -> dict | None:
    if not row:
        return None
    u = dict(row)
    u.pop("password_hash", None)
    return u


def register_user(username: str, password: str) -> dict:
    clean_user = (username or "").strip()
    if not re.match(r"^[A-Za-z0-9_\-\.]{3,24}$", clean_user):
        raise ValueError("Username must be 3–24 characters (letters, numbers, _, -, .).")
    if len(password or "") < 6:
        raise ValueError("Password must be at least 6 characters.")

    conn = get_conn()
    cur = conn.cursor()
    exists = cur.execute("SELECT id FROM users WHERE username = ?", (clean_user,)).fetchone()
    if exists:
        conn.close()
        raise ValueError("That username is already taken. Try signing in instead.")

    wallet_addr = f"NCTR...{os.urandom(3).hex()} (@{clean_user})"
    pw_hash = generate_password_hash(password)
    now = utc_now()
    cur.execute(
        """
        INSERT INTO users (username, password_hash, wallet_address, wallet_balance, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (clean_user, pw_hash, wallet_addr, FOUNDING_MEMBER_GRANT, now),
    )
    user_id = cur.lastrowid

    tx_hash = make_tx_hash(f"welcome:{user_id}")
    cur.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, metadata, created_at)
        VALUES (?, ?, 'WELCOME_GRANT', ?, ?, 0, 0, ?, ?)
        """,
        (
            user_id,
            tx_hash,
            f"@{clean_user} joined NECTAR Community (+{int(FOUNDING_MEMBER_GRANT)} NCTR Founding Member Grant)",
            FOUNDING_MEMBER_GRANT,
            json.dumps({"username": clean_user}),
            now,
        ),
    )
    conn.commit()
    user = _safe_user(cur.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())
    conn.close()
    sync_history_json()
    return user


def authenticate_user(username: str, password: str) -> dict:
    clean_user = (username or "").strip()
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE username = ?", (clean_user,)).fetchone()
    conn.close()
    if not row or not check_password_hash(row["password_hash"], password or ""):
        raise ValueError("Invalid username or password.")
    return _safe_user(row)


def get_user(user_id: int | None) -> dict | None:
    if not user_id:
        return None
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return _safe_user(row)


def list_users() -> list[dict]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
    conn.close()
    return [_safe_user(r) for r in rows]


def sync_history_json() -> None:
    conn = get_conn()
    cur = conn.cursor()
    state = dict(cur.execute("SELECT * FROM protocol_state WHERE id = 1").fetchone())
    member_count = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    audits = [dict(r) for r in cur.execute("SELECT * FROM audits ORDER BY id DESC").fetchall()]
    for a in audits:
        try:
            a["red_flags"] = json.loads(a["red_flags"])
        except Exception:
            a["red_flags"] = []
    certificates = [dict(r) for r in cur.execute("SELECT * FROM certificates ORDER BY id DESC").fetchall()]
    positions = [dict(r) for r in cur.execute("SELECT * FROM positions ORDER BY id DESC").fetchall()]
    transactions = [dict(r) for r in cur.execute("SELECT * FROM transactions ORDER BY id DESC").fetchall()]
    conn.close()

    payload = {
        "updated_at": utc_now(),
        "protocol_state": {**state, "member_count": member_count},
        "counts": {
            "members": member_count,
            "audits": len(audits),
            "certificates": len(certificates),
            "positions": len(positions),
            "transactions": len(transactions),
        },
        "positions": positions,
        "certificates": certificates,
        "audits": audits,
        "transactions": transactions,
    }
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(HISTORY_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def get_full_state(user_id: int | None = None, gemini_configured: bool = False) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    proto = dict(cur.execute("SELECT * FROM protocol_state WHERE id = 1").fetchone())
    member_count = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    user = _safe_user(cur.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()) if user_id else None

    vaults = [dict(r) for r in cur.execute("SELECT * FROM vaults ORDER BY id ASC").fetchall()]
    audits = [dict(r) for r in cur.execute("SELECT * FROM audits ORDER BY id DESC LIMIT 40").fetchall()]
    for a in audits:
        try:
            a["red_flags"] = json.loads(a["red_flags"])
        except Exception:
            a["red_flags"] = []

    if user:
        positions = [dict(r) for r in cur.execute("SELECT * FROM positions WHERE user_id = ? ORDER BY id DESC", (user["id"],)).fetchall()]
        certificates = [dict(r) for r in cur.execute("SELECT * FROM certificates WHERE user_id = ? ORDER BY id DESC", (user["id"],)).fetchall()]
        voted_verifications = [
            r["target_id"]
            for r in cur.execute(
                "SELECT target_id FROM user_votes WHERE user_id = ? AND target_type = 'VERIFICATION'", (user["id"],)
            ).fetchall()
        ]
        voted_proposals = [
            r["target_id"]
            for r in cur.execute(
                "SELECT target_id FROM user_votes WHERE user_id = ? AND target_type = 'PROPOSAL'", (user["id"],)
            ).fetchall()
        ]
    else:
        positions = []
        certificates = []
        voted_verifications = []
        voted_proposals = []

    proposals = [dict(r) for r in cur.execute("SELECT * FROM proposals ORDER BY id ASC").fetchall()]
    queue_rows = [dict(r) for r in cur.execute("SELECT * FROM verification_queue ORDER BY id DESC").fetchall()]
    for q in queue_rows:
        q["notes"] = [
            dict(n)
            for n in cur.execute("SELECT * FROM verification_notes WHERE queue_id = ? ORDER BY id DESC", (q["id"],)).fetchall()
        ]
    transactions = [dict(r) for r in cur.execute("SELECT * FROM transactions ORDER BY id DESC LIMIT 50").fetchall()]
    conn.close()

    active_positions = [p for p in positions if p["status"] == "ACTIVE"]
    total_staked = round(sum(p["staked_nctr"] for p in active_positions), 2)
    claimable_yield = round(sum(p["accrued_yield_nctr"] for p in active_positions), 2)
    projected_annual_yield = round(sum(p["staked_nctr"] * (p["est_apy"] / 100.0) for p in active_positions), 2)
    weighted_apy = round((projected_annual_yield / total_staked * 100.0) if total_staked > 0 else 0.0, 2)
    circulating = max(0.0, proto["total_supply"] - proto["total_burned"])

    return {
        "user": user,
        "state": {
            "wallet_balance": user["wallet_balance"] if user else 0.0,
            "wallet_address": user["wallet_address"] if user else "Guest (Sign in to participate)",
            "total_profit_claimed": user["total_profit_claimed"] if user else 0.0,
            "total_cashed_out_gbp": user["total_cashed_out_gbp"] if user else 0.0,
            "total_supply": proto["total_supply"],
            "circulating_supply": circulating,
            "total_burned": proto["total_burned"],
            "treasury_balance": proto["treasury_balance"],
            "ops_treasury_balance": proto.get("ops_treasury_balance", 7125.0),
            "ops_withdrawn_nctr": proto.get("ops_withdrawn_nctr", 0.0),
            "ops_withdrawn_gbp": proto.get("ops_withdrawn_gbp", 0.0),
            "nctr_price_gbp": proto["nctr_price_gbp"],
            "member_count": member_count,
            "total_staked_nctr": total_staked,
            "claimable_yield_nctr": claimable_yield,
            "projected_annual_yield_nctr": projected_annual_yield,
            "weighted_apy": weighted_apy,
            "voted_verifications": voted_verifications,
            "voted_proposals": voted_proposals,
            "gemini_configured": gemini_configured,
        },
        "vaults": vaults,
        "positions": positions,
        "audits": audits,
        "certificates": certificates,
        "proposals": proposals,
        "verification_queue": queue_rows,
        "transactions": transactions,
    }


def _require_user(cur: sqlite3.Cursor, user_id: int) -> dict:
    row = cur.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise ValueError("Please sign in or create a free member account first.")
    return dict(row)


def swap_fiat_to_nctr(user_id: int, amount_nctr: float, wallet_address: str | None = None) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    user = _require_user(cur, user_id)
    proto = dict(cur.execute("SELECT * FROM protocol_state WHERE id = 1").fetchone())

    new_balance = round(user["wallet_balance"] + amount_nctr, 2)
    new_price = round(proto["nctr_price_gbp"] + (amount_nctr / 1000000.0) * 0.05, 4)
    active_wallet = wallet_address.strip() if wallet_address and wallet_address.strip() else user["wallet_address"]
    gbp_cost = round(amount_nctr * proto["nctr_price_gbp"], 2)
    tx_hash = make_tx_hash(f"swap:{user_id}:{amount_nctr}")
    now = utc_now()

    cur.execute(
        "UPDATE users SET wallet_balance = ?, wallet_address = ? WHERE id = ?",
        (new_balance, active_wallet, user_id),
    )
    cur.execute(
        "UPDATE protocol_state SET nctr_price_gbp = ?, updated_at = ? WHERE id = 1",
        (new_price, now),
    )
    cur.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, metadata, created_at)
        VALUES (?, ?, 'SWAP', ?, ?, 0, 0, ?, ?)
        """,
        (
            user_id,
            tx_hash,
            f"@{user['username']} swapped £{gbp_cost:.2f} → {int(amount_nctr)} NCTR",
            amount_nctr,
            json.dumps({"gbp_cost": gbp_cost, "rate_gbp": proto["nctr_price_gbp"]}),
            now,
        ),
    )
    conn.commit()
    conn.close()
    sync_history_json()
    return {"tx_hash": tx_hash, "amount_nctr": amount_nctr, "gbp_cost": gbp_cost, "new_balance": new_balance}


def sell_nctr_to_fiat(user_id: int, amount_nctr: float) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    user = _require_user(cur, user_id)
    proto = dict(cur.execute("SELECT * FROM protocol_state WHERE id = 1").fetchone())
    if user["wallet_balance"] < amount_nctr:
        conn.close()
        raise ValueError(f"Insufficient balance: you have {user['wallet_balance']} NCTR available to cash out.")

    gbp_received = round(amount_nctr * proto["nctr_price_gbp"], 2)
    new_balance = round(user["wallet_balance"] - amount_nctr, 2)
    new_cashed = round(user["total_cashed_out_gbp"] + gbp_received, 2)
    tx_hash = make_tx_hash(f"cashout:{user_id}:{amount_nctr}")
    now = utc_now()

    cur.execute(
        "UPDATE users SET wallet_balance = ?, total_cashed_out_gbp = ? WHERE id = ?",
        (new_balance, new_cashed, user_id),
    )
    cur.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, metadata, created_at)
        VALUES (?, ?, 'CASH_OUT', ?, ?, 0, 0, ?, ?)
        """,
        (
            user_id,
            tx_hash,
            f"@{user['username']} cashed out {amount_nctr:.2f} NCTR → £{gbp_received:.2f} GBP",
            -amount_nctr,
            json.dumps({"gbp_received": gbp_received, "rate_gbp": proto["nctr_price_gbp"]}),
            now,
        ),
    )
    conn.commit()
    conn.close()
    sync_history_json()
    return {"tx_hash": tx_hash, "amount_nctr": amount_nctr, "gbp_received": gbp_received, "new_balance": new_balance}


def set_wallet_address(user_id: int, wallet_address: str) -> None:
    conn = get_conn()
    conn.execute("UPDATE users SET wallet_address = ? WHERE id = ?", (wallet_address, user_id))
    conn.commit()
    conn.close()
    sync_history_json()


def record_audit(user_id: int, description: str, result: dict, engine: str, cost_nctr: float = 25.0) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    user = _require_user(cur, user_id)
    proto = dict(cur.execute("SELECT * FROM protocol_state WHERE id = 1").fetchone())
    if user["wallet_balance"] < cost_nctr:
        conn.close()
        raise ValueError(f"Insufficient balance: need {cost_nctr} NCTR, have {user['wallet_balance']} NCTR.")

    # 40% Burn / 40% Pollinator Treasury / 20% Operations & Founder Treasury
    burn_part = round(cost_nctr * 0.40, 2)
    treasury_part = round(cost_nctr * 0.40, 2)
    ops_part = round(cost_nctr - burn_part - treasury_part, 2)
    new_balance = round(user["wallet_balance"] - cost_nctr, 2)
    new_burned = round(proto["total_burned"] + burn_part, 2)
    new_treasury = round(proto["treasury_balance"] + treasury_part, 2)
    new_ops = round(proto.get("ops_treasury_balance", 7125.0) + ops_part, 2)
    now = utc_now()
    tx_hash = make_tx_hash(f"audit:{user_id}:{result.get('project_name', 'unknown')}")

    cur.execute("UPDATE users SET wallet_balance = ? WHERE id = ?", (new_balance, user_id))
    cur.execute(
        "UPDATE protocol_state SET total_burned = ?, treasury_balance = ?, ops_treasury_balance = ?, updated_at = ? WHERE id = 1",
        (new_burned, new_treasury, new_ops, now),
    )
    cur.execute(
        """
        INSERT INTO audits (
            user_id, project_name, description, verdict, vegan_score, pollinator_score,
            planet_impact_score, summary, red_flags, engine, cost_nctr, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            result.get("project_name", "Unnamed Project"),
            description,
            result.get("verdict", "REJECTED"),
            int(result.get("vegan_score", 0)),
            int(result.get("pollinator_score", 0)),
            int(result.get("planet_impact_score", 0)),
            result.get("summary", ""),
            json.dumps(result.get("red_flags", [])),
            engine,
            cost_nctr,
            now,
        ),
    )
    audit_id = cur.lastrowid

    cur.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, metadata, created_at)
        VALUES (?, ?, 'AUDIT', ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            tx_hash,
            f"@{user['username']} audited {result.get('project_name', 'Project')} ({result.get('verdict')})",
            -cost_nctr,
            burn_part,
            treasury_part,
            json.dumps({"audit_id": audit_id, "engine": engine}),
            now,
        ),
    )
    conn.commit()
    audit_row = dict(cur.execute("SELECT * FROM audits WHERE id = ?", (audit_id,)).fetchone())
    audit_row["red_flags"] = json.loads(audit_row["red_flags"])
    conn.close()
    sync_history_json()
    return audit_row


def fund_vault(user_id: int, vault_id: int, cert_generator_fn) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    user = _require_user(cur, user_id)
    vault = cur.execute("SELECT * FROM vaults WHERE id = ?", (vault_id,)).fetchone()
    if not vault:
        conn.close()
        raise ValueError("Vault not found.")
    vault = dict(vault)
    proto = dict(cur.execute("SELECT * FROM protocol_state WHERE id = 1").fetchone())
    cost = float(vault["cost_nctr"])
    if user["wallet_balance"] < cost:
        conn.close()
        raise ValueError(f"Token Gate Locked: You need {int(cost)} NCTR to stake in this vault.")

    fee = round(cost * 0.05, 2)
    staked_principal = round(cost - fee, 2)
    # 40% Burn / 40% Pollinator Treasury / 20% Operations & Founder Treasury
    burn_part = round(fee * 0.40, 2)
    treasury_part = round(fee * 0.40, 2)
    ops_part = round(fee - burn_part - treasury_part, 2)
    new_balance = round(user["wallet_balance"] - cost, 2)
    new_burned = round(proto["total_burned"] + burn_part, 2)
    new_treasury = round(proto["treasury_balance"] + treasury_part, 2)
    new_ops = round(proto.get("ops_treasury_balance", 7125.0) + ops_part, 2)
    new_funded = round(vault["funded_nctr"] + staked_principal, 2)
    now = utc_now()
    tx_hash = make_tx_hash(f"vault:{user_id}:{vault_id}:{cost}")
    cert_code = f"NCTR-{int.from_bytes(os.urandom(3), 'big') % 900000 + 100000}"

    file_info = cert_generator_fn(
        cert_code=cert_code,
        tx_hash=tx_hash,
        vault_name=vault["name"],
        category=vault["category"],
        location=vault["location"],
        amount_nctr=cost,
        burned_nctr=burn_part,
        treasury_nctr=treasury_part,
        impact_metric=vault["impact_metric"],
        wallet_address=user["wallet_address"],
        vegan_score=vault["vegan_score"],
        pollinator_score=vault["pollinator_score"],
        planet_score=vault["planet_score"],
        issued_at=now,
    )

    cur.execute("UPDATE users SET wallet_balance = ? WHERE id = ?", (new_balance, user_id))
    cur.execute(
        "UPDATE protocol_state SET total_burned = ?, treasury_balance = ?, ops_treasury_balance = ?, updated_at = ? WHERE id = 1",
        (new_burned, new_treasury, new_ops, now),
    )
    cur.execute("UPDATE vaults SET funded_nctr = ? WHERE id = ?", (new_funded, vault_id))

    cur.execute(
        """
        INSERT INTO positions (
            user_id, vault_id, vault_name, category, staked_nctr, est_apy,
            accrued_yield_nctr, days_elapsed, cert_code, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?, 'ACTIVE', ?)
        """,
        (user_id, vault_id, vault["name"], vault["category"], staked_principal, float(vault["est_apy"]), cert_code, now),
    )

    cur.execute(
        """
        INSERT INTO certificates (
            user_id, cert_code, tx_hash, vault_id, vault_name, category, amount_nctr,
            burned_nctr, treasury_nctr, impact_metric, wallet_address,
            file_url, file_path, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            cert_code,
            tx_hash,
            vault_id,
            vault["name"],
            vault["category"],
            cost,
            burn_part,
            treasury_part,
            vault["impact_metric"],
            user["wallet_address"],
            file_info["file_url"],
            file_info["file_path"],
            now,
        ),
    )
    cert_id = cur.lastrowid

    cur.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, metadata, created_at)
        VALUES (?, ?, 'VAULT_STAKE', ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            tx_hash,
            f"@{user['username']} staked {staked_principal:.0f} NCTR in {vault['name']} ({vault['est_apy']}% APY) • {cert_code}",
            -cost,
            burn_part,
            treasury_part,
            json.dumps({"cert_code": cert_code, "vault_id": vault_id, "est_apy": vault["est_apy"]}),
            now,
        ),
    )

    conn.commit()
    cert = dict(cur.execute("SELECT * FROM certificates WHERE id = ?", (cert_id,)).fetchone())
    conn.close()
    sync_history_json()
    return cert


def simulate_yield_days(user_id: int, days: int = 30) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    _require_user(cur, user_id)
    active = cur.execute("SELECT * FROM positions WHERE user_id = ? AND status = 'ACTIVE'", (user_id,)).fetchall()
    if not active:
        conn.close()
        raise ValueError("Stake in at least one Impact Vault first to start earning yield.")

    total_added = 0.0
    for p in active:
        daily_rate = (float(p["est_apy"]) / 100.0) / 365.0
        earned = round(float(p["staked_nctr"]) * daily_rate * days, 2)
        total_added += earned
        cur.execute(
            """
            UPDATE positions
            SET accrued_yield_nctr = ROUND(accrued_yield_nctr + ?, 2),
                days_elapsed = days_elapsed + ?
            WHERE id = ?
            """,
            (earned, days, p["id"]),
        )

    proto = dict(cur.execute("SELECT * FROM protocol_state WHERE id = 1").fetchone())
    price_bump = round(proto["nctr_price_gbp"] * (1 + 0.008 * (days / 30.0)), 4)
    cur.execute("UPDATE protocol_state SET nctr_price_gbp = ?, updated_at = ? WHERE id = 1", (price_bump, utc_now()))

    conn.commit()
    conn.close()
    sync_history_json()
    return {"days": days, "yield_added_nctr": round(total_added, 2), "new_price_gbp": price_bump}


def claim_all_yield(user_id: int) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    user = _require_user(cur, user_id)
    active = cur.execute(
        "SELECT * FROM positions WHERE user_id = ? AND status = 'ACTIVE' AND accrued_yield_nctr > 0", (user_id,)
    ).fetchall()
    if not active:
        conn.close()
        raise ValueError("No accrued yield to claim yet. Click 'Simulate +30 Days' to watch rewards accrue!")

    total_yield = round(sum(float(p["accrued_yield_nctr"]) for p in active), 2)
    proto = dict(cur.execute("SELECT * FROM protocol_state WHERE id = 1").fetchone())
    new_balance = round(user["wallet_balance"] + total_yield, 2)
    new_claimed = round(user["total_profit_claimed"] + total_yield, 2)
    tx_hash = make_tx_hash(f"claim:{user_id}:{total_yield}")
    now = utc_now()

    cur.execute("UPDATE positions SET accrued_yield_nctr = 0 WHERE user_id = ? AND status = 'ACTIVE'", (user_id,))
    cur.execute(
        "UPDATE users SET wallet_balance = ?, total_profit_claimed = ? WHERE id = ?",
        (new_balance, new_claimed, user_id),
    )
    cur.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, metadata, created_at)
        VALUES (?, ?, 'YIELD_CLAIM', ?, ?, 0, 0, ?, ?)
        """,
        (
            user_id,
            tx_hash,
            f"@{user['username']} claimed +{total_yield:.2f} NCTR yield (≈ £{total_yield * proto['nctr_price_gbp']:.2f})",
            total_yield,
            json.dumps({"gbp_value": round(total_yield * proto["nctr_price_gbp"], 2)}),
            now,
        ),
    )
    conn.commit()
    conn.close()
    sync_history_json()
    return {"claimed_nctr": total_yield, "gbp_value": round(total_yield * proto["nctr_price_gbp"], 2)}


def unstake_position(user_id: int, position_id: int) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    user = _require_user(cur, user_id)
    pos = cur.execute(
        "SELECT * FROM positions WHERE id = ? AND user_id = ? AND status = 'ACTIVE'", (position_id, user_id)
    ).fetchone()
    if not pos:
        conn.close()
        raise ValueError("Active position not found.")

    returned_principal = float(pos["staked_nctr"])
    returned_yield = float(pos["accrued_yield_nctr"])
    total_return = round(returned_principal + returned_yield, 2)
    new_balance = round(user["wallet_balance"] + total_return, 2)
    new_claimed = round(user["total_profit_claimed"] + returned_yield, 2)
    tx_hash = make_tx_hash(f"unstake:{user_id}:{position_id}")
    now = utc_now()

    cur.execute("UPDATE positions SET status = 'UNSTAKED', accrued_yield_nctr = 0 WHERE id = ?", (position_id,))
    cur.execute(
        "UPDATE vaults SET funded_nctr = MAX(0, ROUND(funded_nctr - ?, 2)) WHERE id = ?",
        (returned_principal, pos["vault_id"]),
    )
    cur.execute(
        "UPDATE users SET wallet_balance = ?, total_profit_claimed = ? WHERE id = ?",
        (new_balance, new_claimed, user_id),
    )
    cur.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, metadata, created_at)
        VALUES (?, ?, 'UNSTAKE', ?, ?, 0, 0, ?, ?)
        """,
        (
            user_id,
            tx_hash,
            f"@{user['username']} unstaked {pos['vault_name']} (+{returned_principal:.0f} principal + {returned_yield:.2f} yield)",
            total_return,
            json.dumps({"position_id": position_id}),
            now,
        ),
    )
    conn.commit()
    conn.close()
    sync_history_json()
    return {"returned_nctr": total_return, "principal": returned_principal, "yield": returned_yield}


def vote_proposal(user_id: int, proposal_id: int, support: bool, vote_cost: float = 10.0) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    user = _require_user(cur, user_id)
    prop = cur.execute("SELECT * FROM proposals WHERE id = ?", (proposal_id,)).fetchone()
    if not prop:
        conn.close()
        raise ValueError("Proposal not found.")

    already = cur.execute(
        "SELECT id FROM user_votes WHERE user_id = ? AND target_type = 'PROPOSAL' AND target_id = ?",
        (user_id, proposal_id),
    ).fetchone()
    if already:
        conn.close()
        raise ValueError("You have already voted on this DAO grant proposal (1 vote per member).")

    if user["wallet_balance"] < vote_cost:
        conn.close()
        raise ValueError(f"Token Gate Locked: Commit {int(vote_cost)} NCTR to vote on treasury grants.")

    proto = dict(cur.execute("SELECT * FROM protocol_state WHERE id = 1").fetchone())
    burn_part = round(vote_cost * 0.40, 2)
    treasury_part = round(vote_cost * 0.40, 2)
    ops_part = round(vote_cost - burn_part - treasury_part, 2)
    new_balance = round(user["wallet_balance"] - vote_cost, 2)
    new_burned = round(proto["total_burned"] + burn_part, 2)
    new_treasury = round(proto["treasury_balance"] + treasury_part, 2)
    new_ops = round(proto.get("ops_treasury_balance", 7125.0) + ops_part, 2)
    now = utc_now()
    tx_hash = make_tx_hash(f"vote:{user_id}:{proposal_id}:{support}")

    cur.execute("UPDATE users SET wallet_balance = ? WHERE id = ?", (new_balance, user_id))
    cur.execute(
        "UPDATE protocol_state SET total_burned = ?, treasury_balance = ?, ops_treasury_balance = ?, updated_at = ? WHERE id = 1",
        (new_burned, new_treasury, new_ops, now),
    )
    cur.execute(
        "INSERT INTO user_votes (user_id, target_type, target_id, support, created_at) VALUES (?, 'PROPOSAL', ?, ?, ?)",
        (user_id, proposal_id, 1 if support else 0, now),
    )
    if support:
        cur.execute("UPDATE proposals SET votes_for = votes_for + 1 WHERE id = ?", (proposal_id,))
    else:
        cur.execute("UPDATE proposals SET votes_against = votes_against + 1 WHERE id = ?", (proposal_id,))

    cur.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, metadata, created_at)
        VALUES (?, ?, 'GOVERNANCE_VOTE', ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            tx_hash,
            f"@{user['username']} voted {'FOR' if support else 'AGAINST'}: {prop['title']}",
            -vote_cost,
            burn_part,
            treasury_part,
            json.dumps({"proposal_id": proposal_id, "support": support}),
            now,
        ),
    )

    conn.commit()
    updated = dict(cur.execute("SELECT * FROM proposals WHERE id = ?", (proposal_id,)).fetchone())
    conn.close()
    sync_history_json()
    return updated


def submit_audit_to_verification(
    audit_id: int,
    category: str = "COMMUNITY VERIFIED",
    location: str = "Community-Submitted Eco Project",
    cost_nctr: float = 100.0,
    est_apy: float = 9.2,
    impact_metric: str = "Verified 100% vegan & pollinator-safe impact unit",
) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    audit = cur.execute("SELECT * FROM audits WHERE id = ?", (audit_id,)).fetchone()
    if not audit:
        conn.close()
        raise ValueError("Audit record not found.")
    if audit["verdict"] != "APPROVED":
        conn.close()
        raise ValueError("Only AI-APPROVED projects can enter Stage 2 Community Verification.")

    existing = cur.execute("SELECT * FROM verification_queue WHERE audit_id = ?", (audit_id,)).fetchone()
    if existing:
        res = dict(existing)
        conn.close()
        return res

    now = utc_now()
    cur.execute(
        """
        INSERT INTO verification_queue (
            audit_id, project_name, category, location, description,
            cost_nctr, est_apy, impact_metric, vegan_score, pollinator_score,
            planet_score, votes_for, votes_against, quorum_required, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 3, 'PENDING', ?)
        """,
        (
            audit_id,
            audit["project_name"],
            category,
            location,
            audit["summary"],
            max(25.0, float(cost_nctr)),
            max(4.0, float(est_apy)),
            impact_metric,
            audit["vegan_score"],
            audit["pollinator_score"],
            audit["planet_impact_score"],
            now,
        ),
    )
    qid = cur.lastrowid
    conn.commit()
    row = dict(cur.execute("SELECT * FROM verification_queue WHERE id = ?", (qid,)).fetchone())
    conn.close()
    sync_history_json()
    return row


def vote_verification_candidate(
    user_id: int, queue_id: int, support: bool, field_note: str = "", vote_cost: float = 5.0
) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    user = _require_user(cur, user_id)
    cand = cur.execute("SELECT * FROM verification_queue WHERE id = ?", (queue_id,)).fetchone()
    if not cand:
        conn.close()
        raise ValueError("Verification candidate not found.")
    if cand["status"] != "PENDING":
        conn.close()
        raise ValueError(f"This project has already been finalized ({cand['status']}).")

    already = cur.execute(
        "SELECT id FROM user_votes WHERE user_id = ? AND target_type = 'VERIFICATION' AND target_id = ?",
        (user_id, queue_id),
    ).fetchone()
    if already:
        conn.close()
        raise ValueError("You have already voted on this project (1 vote per member to keep verification fair).")

    if user["wallet_balance"] < vote_cost:
        conn.close()
        raise ValueError(f"Token Gate Locked: Commit {int(vote_cost)} NCTR skin-in-the-game to vote on project verification.")

    proto = dict(cur.execute("SELECT * FROM protocol_state WHERE id = 1").fetchone())
    burn_part = round(vote_cost * 0.40, 2)
    treasury_part = round(vote_cost * 0.40, 2)
    ops_part = round(vote_cost - burn_part - treasury_part, 2)
    new_balance = round(user["wallet_balance"] - vote_cost, 2)
    new_burned = round(proto["total_burned"] + burn_part, 2)
    new_treasury = round(proto["treasury_balance"] + treasury_part, 2)
    new_ops = round(proto.get("ops_treasury_balance", 7125.0) + ops_part, 2)
    now = utc_now()
    tx_hash = make_tx_hash(f"verify:{user_id}:{queue_id}:{support}")

    votes_for = cand["votes_for"] + (1 if support else 0)
    votes_against = cand["votes_against"] + (0 if support else 1)
    total_votes = votes_for + votes_against
    quorum = cand["quorum_required"]
    approval_ratio = (votes_for / total_votes) if total_votes > 0 else 0.0

    new_status = "PENDING"
    graduated_vault_id = cand["graduated_vault_id"]
    bounty_paid = 0.0

    if votes_for >= quorum and approval_ratio >= 0.70:
        new_status = "VERIFIED"
        slug = f"verified-{queue_id}-{os.urandom(3).hex()}"
        cur.execute(
            """
            INSERT INTO vaults (
                slug, category, name, location, description, cost_nctr,
                target_nctr, funded_nctr, impact_metric, est_apy, yield_source,
                vegan_score, pollinator_score, planet_score, source_audit_id, pool_type, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, 'PARTNER', ?)
            """,
            (
                slug,
                cand["category"],
                cand["project_name"],
                cand["location"],
                cand["description"],
                cand["cost_nctr"],
                cand["cost_nctr"] * 50,
                cand["impact_metric"],
                cand["est_apy"],
                "AI + Community Verified ethical partner revenue & green credit share",
                cand["vegan_score"],
                cand["pollinator_score"],
                cand["planet_score"],
                cand["audit_id"],
                now,
            ),
        )
        graduated_vault_id = cur.lastrowid
        if cand["audit_id"]:
            cur.execute("UPDATE audits SET promoted_vault_id = ? WHERE id = ?", (graduated_vault_id, cand["audit_id"]))
    elif votes_against >= quorum or (total_votes >= quorum and approval_ratio < 0.50):
        new_status = "REJECTED"
        if not support:
            bounty_paid = 15.0
            new_balance = round(new_balance + bounty_paid, 2)

    cur.execute("UPDATE users SET wallet_balance = ? WHERE id = ?", (new_balance, user_id))
    cur.execute(
        "UPDATE protocol_state SET total_burned = ?, treasury_balance = ?, ops_treasury_balance = ?, updated_at = ? WHERE id = 1",
        (new_burned, new_treasury, new_ops, now),
    )
    cur.execute(
        "INSERT INTO user_votes (user_id, target_type, target_id, support, created_at) VALUES (?, 'VERIFICATION', ?, ?, ?)",
        (user_id, queue_id, 1 if support else 0, now),
    )
    cur.execute(
        "UPDATE verification_queue SET votes_for = ?, votes_against = ?, status = ?, graduated_vault_id = ? WHERE id = ?",
        (votes_for, votes_against, new_status, graduated_vault_id, queue_id),
    )

    clean_note = field_note.strip()
    if clean_note:
        cur.execute(
            """
            INSERT INTO verification_notes (queue_id, voter_wallet, support, field_note, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (queue_id, user["wallet_address"], 1 if support else 0, clean_note, now),
        )

    tx_title = f"@{user['username']} {'VERIFIED' if support else 'FLAGGED'} {cand['project_name']}"
    if new_status == "VERIFIED":
        tx_title += " → GRADUATED TO LIVE VAULT!"
    elif new_status == "REJECTED":
        tx_title += f" → REJECTED (+{int(bounty_paid)} NCTR Whistleblower Bounty)" if bounty_paid else " → REJECTED"

    cur.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, metadata, created_at)
        VALUES (?, ?, 'COMMUNITY_VERIFY', ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            tx_hash,
            tx_title,
            round(-vote_cost + bounty_paid, 2),
            burn_part,
            treasury_part,
            json.dumps({"queue_id": queue_id, "support": support, "new_status": new_status, "bounty_paid": bounty_paid}),
            now,
        ),
    )

    conn.commit()
    updated = dict(cur.execute("SELECT * FROM verification_queue WHERE id = ?", (queue_id,)).fetchone())
    conn.close()
    sync_history_json()
    return {"candidate": updated, "new_status": new_status, "bounty_paid": bounty_paid}


def withdraw_ops_treasury(amount_nctr: float, method: str = "Stripe -> UK Bank", destination: str = "Founder Operations Account") -> dict:
    conn = get_conn()
    cur = conn.cursor()
    proto = dict(cur.execute("SELECT * FROM protocol_state WHERE id = 1").fetchone())
    avail = float(proto.get("ops_treasury_balance", 0.0))
    if amount_nctr <= 0 or amount_nctr > avail:
        conn.close()
        raise ValueError(f"Enter an amount between 1 and {avail:.2f} NCTR available in Operations Treasury.")

    gbp_val = round(amount_nctr * float(proto["nctr_price_gbp"]), 2)
    new_ops = round(avail - amount_nctr, 2)
    new_w_nctr = round(float(proto.get("ops_withdrawn_nctr", 0.0)) + amount_nctr, 2)
    new_w_gbp = round(float(proto.get("ops_withdrawn_gbp", 0.0)) + gbp_val, 2)
    tx_hash = make_tx_hash(f"ops_withdraw:{amount_nctr}")
    now = utc_now()

    cur.execute(
        """
        UPDATE protocol_state
        SET ops_treasury_balance = ?, ops_withdrawn_nctr = ?, ops_withdrawn_gbp = ?, updated_at = ?
        WHERE id = 1
        """,
        (new_ops, new_w_nctr, new_w_gbp, now),
    )
    cur.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, ops_nctr, metadata, created_at)
        VALUES (0, ?, 'OPS_WITHDRAWAL', ?, ?, 0, 0, ?, ?, ?)
        """,
        (
            tx_hash,
            f"Operations Payout ({method}): {amount_nctr:.0f} NCTR (≈ £{gbp_val:.2f}) → {destination}",
            -amount_nctr,
            -amount_nctr,
            json.dumps({"method": method, "destination": destination, "gbp_value": gbp_val}),
            now,
        ),
    )
    conn.commit()
    conn.close()
    sync_history_json()
    return {"tx_hash": tx_hash, "amount_nctr": amount_nctr, "gbp_value": gbp_val, "method": method}
