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


def _db_url() -> str:
    url = (os.environ.get("DATABASE_URL") or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return url


def is_postgres() -> bool:
    return _db_url().startswith("postgresql://")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class DBConnection:
    """Thin dual-backend wrapper supporting both Supabase PostgreSQL and local SQLite."""

    def __init__(self):
        self.pg = is_postgres()
        if self.pg:
            import psycopg2
            import psycopg2.extras

            self._conn = psycopg2.connect(_db_url(), cursor_factory=psycopg2.extras.RealDictCursor)
        else:
            os.makedirs(DATA_DIR, exist_ok=True)
            self._conn = sqlite3.connect(DB_PATH)
            self._conn.row_factory = sqlite3.Row

    def _adapt(self, sql: str) -> str:
        if not self.pg:
            return sql
        sql = sql.replace("%", "%%")
        sql = sql.replace("?", "%s")
        sql = re.sub(r"\bMAX\(0,\s*ROUND\(", "GREATEST(0, ROUND(", sql, flags=re.IGNORECASE)
        return sql

    def execute(self, sql: str, params=()):
        cur = self._conn.cursor()
        cur.execute(self._adapt(sql), params)
        return cur

    def insert_returning_id(self, sql: str, params=()) -> int:
        if self.pg:
            cur = self._conn.cursor()
            cur.execute(self._adapt(sql) + " RETURNING id", params)
            row = cur.fetchone()
            return int(row["id"])
        cur = self._conn.cursor()
        cur.execute(sql, params)
        return int(cur.lastrowid)

    def fetchone(self, sql: str, params=()):
        row = self.execute(sql, params).fetchone()
        return dict(row) if row is not None else None

    def fetchall(self, sql: str, params=()) -> list[dict]:
        return [dict(r) for r in self.execute(sql, params).fetchall()]

    def scalar(self, sql: str, params=()):
        row = self.execute(sql, params).fetchone()
        if row is None:
            return None
        return list(dict(row).values())[0]

    def commit(self):
        self._conn.commit()

    def close(self):
        self._conn.close()


def get_conn() -> DBConnection:
    return DBConnection()


def _ensure_column(conn: DBConnection, table: str, column: str, sqlite_def: str, pg_def: str | None = None) -> None:
    if conn.pg:
        exists = conn.scalar(
            "SELECT COUNT(*) FROM information_schema.columns WHERE table_name = ? AND column_name = ?",
            (table, column),
        )
        if not exists:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {pg_def or sqlite_def}")
    else:
        cols = [r["name"] for r in conn.fetchall(f"PRAGMA table_info({table})")]
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {sqlite_def}")


def init_db() -> None:
    conn = get_conn()
    pk = "SERIAL PRIMARY KEY" if conn.pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
    num = "DOUBLE PRECISION" if conn.pg else "REAL"
    user_col = "TEXT UNIQUE NOT NULL" if conn.pg else "TEXT UNIQUE NOT NULL COLLATE NOCASE"

    ddl_statements = [
        f"""
        CREATE TABLE IF NOT EXISTS protocol_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            wallet_balance {num} NOT NULL DEFAULT 0,
            total_supply {num} NOT NULL DEFAULT 10000000,
            total_burned {num} NOT NULL DEFAULT 14250,
            treasury_balance {num} NOT NULL DEFAULT 14250,
            ops_treasury_balance {num} NOT NULL DEFAULT 7125,
            ops_withdrawn_nctr {num} NOT NULL DEFAULT 0,
            ops_withdrawn_gbp {num} NOT NULL DEFAULT 0,
            nctr_price_gbp {num} NOT NULL DEFAULT 0.10,
            total_profit_claimed {num} NOT NULL DEFAULT 0,
            total_cashed_out_gbp {num} NOT NULL DEFAULT 0,
            wallet_address TEXT NOT NULL DEFAULT 'NCTR...7f9a',
            updated_at TEXT NOT NULL
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS users (
            id {pk},
            username {user_col},
            password_hash TEXT NOT NULL DEFAULT '',
            wallet_address TEXT UNIQUE NOT NULL,
            wallet_balance {num} NOT NULL DEFAULT 100,
            total_profit_claimed {num} NOT NULL DEFAULT 0,
            total_cashed_out_gbp {num} NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS user_votes (
            id {pk},
            user_id INTEGER NOT NULL,
            target_type TEXT NOT NULL,
            target_id INTEGER NOT NULL,
            support INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, target_type, target_id)
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS vaults (
            id {pk},
            slug TEXT UNIQUE NOT NULL,
            category TEXT NOT NULL,
            name TEXT NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            cost_nctr {num} NOT NULL,
            target_nctr {num} NOT NULL,
            funded_nctr {num} NOT NULL DEFAULT 0,
            impact_metric TEXT NOT NULL,
            est_apy {num} NOT NULL DEFAULT 8.5,
            yield_source TEXT NOT NULL DEFAULT 'Verified green credit sales & protocol revenue share',
            vegan_score INTEGER NOT NULL DEFAULT 98,
            pollinator_score INTEGER NOT NULL DEFAULT 97,
            planet_score INTEGER NOT NULL DEFAULT 95,
            source_audit_id INTEGER,
            pool_type TEXT NOT NULL DEFAULT 'PARTNER',
            created_at TEXT NOT NULL
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS positions (
            id {pk},
            user_id INTEGER NOT NULL DEFAULT 0,
            vault_id INTEGER NOT NULL,
            vault_name TEXT NOT NULL,
            category TEXT NOT NULL,
            staked_nctr {num} NOT NULL,
            est_apy {num} NOT NULL,
            accrued_yield_nctr {num} NOT NULL DEFAULT 0,
            days_elapsed INTEGER NOT NULL DEFAULT 0,
            cert_code TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at TEXT NOT NULL
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS audits (
            id {pk},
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
            cost_nctr {num} NOT NULL DEFAULT 25,
            promoted_vault_id INTEGER,
            created_at TEXT NOT NULL
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS certificates (
            id {pk},
            user_id INTEGER NOT NULL DEFAULT 0,
            cert_code TEXT UNIQUE NOT NULL,
            tx_hash TEXT NOT NULL,
            vault_id INTEGER NOT NULL,
            vault_name TEXT NOT NULL,
            category TEXT NOT NULL,
            amount_nctr {num} NOT NULL,
            burned_nctr {num} NOT NULL,
            treasury_nctr {num} NOT NULL,
            impact_metric TEXT NOT NULL,
            wallet_address TEXT NOT NULL,
            file_url TEXT NOT NULL,
            file_path TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS proposals (
            id {pk},
            title TEXT NOT NULL,
            recipient TEXT NOT NULL,
            description TEXT NOT NULL,
            requested_nctr {num} NOT NULL,
            votes_for INTEGER NOT NULL DEFAULT 0,
            votes_against INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at TEXT NOT NULL
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS transactions (
            id {pk},
            user_id INTEGER NOT NULL DEFAULT 0,
            tx_hash TEXT NOT NULL,
            tx_type TEXT NOT NULL,
            title TEXT NOT NULL,
            amount_nctr {num} NOT NULL,
            burned_nctr {num} NOT NULL DEFAULT 0,
            treasury_nctr {num} NOT NULL DEFAULT 0,
            ops_nctr {num} NOT NULL DEFAULT 0,
            metadata TEXT NOT NULL DEFAULT '{{}}',
            created_at TEXT NOT NULL
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS verification_queue (
            id {pk},
            audit_id INTEGER,
            project_name TEXT NOT NULL,
            category TEXT NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            cost_nctr {num} NOT NULL DEFAULT 100,
            est_apy {num} NOT NULL DEFAULT 9.2,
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
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS verification_notes (
            id {pk},
            queue_id INTEGER NOT NULL,
            voter_wallet TEXT NOT NULL,
            support INTEGER NOT NULL,
            field_note TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """,
    ]
    for stmt in ddl_statements:
        conn.execute(stmt)

    _ensure_column(conn, "protocol_state", "ops_treasury_balance", "REAL NOT NULL DEFAULT 7125", "DOUBLE PRECISION NOT NULL DEFAULT 7125")
    _ensure_column(conn, "protocol_state", "ops_withdrawn_nctr", "REAL NOT NULL DEFAULT 0", "DOUBLE PRECISION NOT NULL DEFAULT 0")
    _ensure_column(conn, "protocol_state", "ops_withdrawn_gbp", "REAL NOT NULL DEFAULT 0", "DOUBLE PRECISION NOT NULL DEFAULT 0")
    _ensure_column(conn, "transactions", "ops_nctr", "REAL NOT NULL DEFAULT 0", "DOUBLE PRECISION NOT NULL DEFAULT 0")

    now = utc_now()
    if conn.scalar("SELECT COUNT(*) FROM protocol_state") == 0:
        conn.execute(
            """
            INSERT INTO protocol_state (
                id, wallet_balance, total_supply, total_burned, treasury_balance,
                ops_treasury_balance, ops_withdrawn_nctr, ops_withdrawn_gbp,
                nctr_price_gbp, total_profit_claimed, total_cashed_out_gbp, wallet_address, updated_at
            ) VALUES (1, 0, 10000000, 14250, 14250, 7125, 0, 0, 0.10, 0, 0, 'NCTR...7f9a', ?)
            """,
            (now,),
        )

    if conn.scalar("SELECT COUNT(*) FROM vaults") == 0:
        seed_vaults = [
            (
                "kent-wild-bee-clover",
                "POLLINATOR HABITAT",
                "Kent Wild Bee & Clover Sanctuary",
                "Kent, United Kingdom",
                "100% pesticide-free native wildflower corridor supporting solitary bees, bumblebees, and natural honeybee foraging with zero commercial exploitation.",
                100, 5000, 2100,
                "25 m² pesticide-free native wildflower habitat protected",
                7.2,
                "UK Biodiversity Net Gain (BNG) credit sales to eco-brands + protocol fee rewards",
                100, 99, 94, None, "PARTNER", now,
            ),
            (
                "agrivoltaic-solar-grid",
                "CLEAN ENERGY RWA",
                "Community Agrivoltaic Solar Micro-Grid",
                "Somerset, United Kingdom",
                "Elevated bifacial solar arrays shading regenerative vegan berry and legume crops—zero animal grazing, zero synthetic herbicides, 100% clean power.",
                150, 12000, 6450,
                "120 kWh verified clean solar power + shaded vegan cropland",
                11.4,
                "Wholesale clean electricity export revenue & Renewable Energy Certificates (RECs)",
                99, 96, 98, None, "PARTNER", now,
            ),
            (
                "norfolk-oat-hemp-transition",
                "VEGAN AGRICULTURE",
                "Norfolk Regenerative Oat & Hemp Transition",
                "Norfolk, United Kingdom",
                "Forward-financing a 40-hectare farm transition to stock-free organic oats, heritage pulses, and carbon-sequestering hemp with pollinator hedgerows.",
                200, 10000, 3800,
                "80 kg CO₂e sequestered + 40 m² stock-free vegan soil restored",
                9.6,
                "Organic plant-based harvest off-take agreements + verified soil carbon credits",
                100, 97, 96, None, "PARTNER", now,
            ),
        ]
        for v in seed_vaults:
            conn.execute(
                """
                INSERT INTO vaults (
                    slug, category, name, location, description, cost_nctr,
                    target_nctr, funded_nctr, impact_metric, est_apy, yield_source,
                    vegan_score, pollinator_score, planet_score, source_audit_id, pool_type, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                v,
            )

    autonomous_pools = [
        (
            "nectar-genesis-fee-pool",
            "AUTONOMOUS PROTOCOL POOL",
            "NECTAR Genesis Fee-Share Pool (Day-1 Ready)",
            "On-Chain Protocol • No Partner Needed",
            "Works from Day 1 with zero registered companies. Stake $NCTR directly into the protocol to earn a continuous share of swap, audit, and eco-credit settlement fees.",
            50, 25000, 8400,
            "Direct protocol fee yield + 40% deflationary $NCTR supply burn",
            8.4,
            "Protocol swap, AI audit, and settlement fee revenue share (zero external dependency)",
            100, 100, 95, None, "AUTONOMOUS", now,
        ),
        (
            "open-registry-solar-pollinator",
            "OPEN REGISTRY RWA",
            "Open-Market Solar & Pollinator Credit Basket",
            "Global Open Registries • No Signup Needed",
            "Automatically purchases publicly verified Renewable Energy Certificates (RECs) and open-registry pollinator biodiversity units—no company onboarding required.",
            100, 15000, 5200,
            "Verified open-registry clean MWh + pesticide-free biodiversity units",
            9.1,
            "Publicly traded Renewable Energy Certificates (RECs) & open biodiversity credit markets",
            100, 98, 97, None, "AUTONOMOUS", now,
        ),
    ]
    for pool in autonomous_pools:
        if conn.scalar("SELECT COUNT(*) FROM vaults WHERE slug = ?", (pool[0],)) == 0:
            conn.execute(
                """
                INSERT INTO vaults (
                    slug, category, name, location, description, cost_nctr,
                    target_nctr, funded_nctr, impact_metric, est_apy, yield_source,
                    vegan_score, pollinator_score, planet_score, source_audit_id, pool_type, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                pool,
            )

    if conn.scalar("SELECT COUNT(*) FROM proposals") == 0:
        for p in [
            ("Grant #01: Urban Rooftop Wildflower Corridors (London)", "London Pollinator Network",
             "Fund 12 pesticide-free native wildflower rooftops across East London to create continuous nectar bridges for solitary bees.",
             3500, 42, 3, "ACTIVE", now),
            ("Grant #02: Open-Source Neonicotinoid Soil Test Kits", "BeeSafe Citizen Science Lab",
             "Distribute 200 free pesticide residue soil-testing kits to community allotments and transitioning vegan farms.",
             2200, 31, 2, "ACTIVE", now),
            ("Grant #03: Solar-Powered Drip Irrigation for Stock-Free Market Garden", "Bristol Plant-Based Co-op",
             "Replace diesel water pumps with zero-emission solar irrigation on a 100% vegan organic vegetable cooperative.",
             4800, 27, 5, "ACTIVE", now),
        ]:
            conn.execute(
                """
                INSERT INTO proposals (
                    title, recipient, description, requested_nctr,
                    votes_for, votes_against, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                p,
            )

    if conn.scalar("SELECT COUNT(*) FROM verification_queue") == 0:
        seed_qid = conn.insert_returning_id(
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
        conn.execute(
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


def _short_wallet(addr: str) -> str:
    if len(addr) <= 14:
        return addr
    return f"{addr[:6]}...{addr[-4:]}"


def login_with_wallet(wallet_address: str) -> tuple[dict, bool]:
    clean = (wallet_address or "").strip()
    if len(clean) < 8 or len(clean) > 128 or " " in clean:
        raise ValueError("Please enter a valid wallet address (8–128 characters, no spaces) or click Connect Phantom.")

    conn = get_conn()
    existing = conn.fetchone("SELECT * FROM users WHERE wallet_address = ?", (clean,))
    if existing:
        conn.close()
        return _safe_user(existing), False

    # Create a clean short display handle from the wallet address
    base_handle = re.sub(r"[^A-Za-z0-9]", "", clean)[:10].lower() or "wallet"
    username = f"w_{base_handle}_{os.urandom(2).hex()}"
    now = utc_now()
    user_id = conn.insert_returning_id(
        """
        INSERT INTO users (username, password_hash, wallet_address, wallet_balance, created_at)
        VALUES (?, '', ?, ?, ?)
        """,
        (username, clean, FOUNDING_MEMBER_GRANT, now),
    )

    tx_hash = make_tx_hash(f"welcome:{user_id}")
    conn.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, ops_nctr, metadata, created_at)
        VALUES (?, ?, 'WELCOME_GRANT', ?, ?, 0, 0, 0, ?, ?)
        """,
        (
            user_id,
            tx_hash,
            f"Wallet {_short_wallet(clean)} joined NECTAR (+{int(FOUNDING_MEMBER_GRANT)} NCTR Founding Grant)",
            FOUNDING_MEMBER_GRANT,
            json.dumps({"wallet_address": clean}),
            now,
        ),
    )
    conn.commit()
    user = _safe_user(conn.fetchone("SELECT * FROM users WHERE id = ?", (user_id,)))
    conn.close()
    sync_history_json()
    return user, True


def register_user(username: str, password: str) -> dict:
    clean_user = (username or "").strip()
    if not re.match(r"^[A-Za-z0-9_\-\.]{3,24}$", clean_user):
        raise ValueError("Username must be 3–24 characters (letters, numbers, _, -, .).")
    if len(password or "") < 6:
        raise ValueError("Password must be at least 6 characters.")

    conn = get_conn()
    if conn.fetchone("SELECT id FROM users WHERE LOWER(username) = LOWER(?)", (clean_user,)):
        conn.close()
        raise ValueError("That username is already taken.")

    wallet_addr = f"NCTR{os.urandom(6).hex()}"
    pw_hash = generate_password_hash(password)
    now = utc_now()
    user_id = conn.insert_returning_id(
        """
        INSERT INTO users (username, password_hash, wallet_address, wallet_balance, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (clean_user, pw_hash, wallet_addr, FOUNDING_MEMBER_GRANT, now),
    )
    conn.commit()
    user = _safe_user(conn.fetchone("SELECT * FROM users WHERE id = ?", (user_id,)))
    conn.close()
    sync_history_json()
    return user


def authenticate_user(username: str, password: str) -> dict:
    clean_user = (username or "").strip()
    conn = get_conn()
    row = conn.fetchone("SELECT * FROM users WHERE LOWER(username) = LOWER(?)", (clean_user,))
    conn.close()
    if not row or not row["password_hash"] or not check_password_hash(row["password_hash"], password or ""):
        raise ValueError("Invalid username or password.")
    return _safe_user(row)


def get_user(user_id: int | None) -> dict | None:
    if not user_id:
        return None
    conn = get_conn()
    row = conn.fetchone("SELECT * FROM users WHERE id = ?", (user_id,))
    conn.close()
    return _safe_user(row)


def list_users() -> list[dict]:
    conn = get_conn()
    rows = conn.fetchall("SELECT * FROM users ORDER BY id DESC")
    conn.close()
    return [_safe_user(r) for r in rows]


def sync_history_json() -> None:
    try:
        conn = get_conn()
        state = conn.fetchone("SELECT * FROM protocol_state WHERE id = 1")
        member_count = conn.scalar("SELECT COUNT(*) FROM users")
        audits = conn.fetchall("SELECT * FROM audits ORDER BY id DESC LIMIT 50")
        for a in audits:
            try:
                a["red_flags"] = json.loads(a["red_flags"])
            except Exception:
                a["red_flags"] = []
        certificates = conn.fetchall("SELECT * FROM certificates ORDER BY id DESC LIMIT 50")
        positions = conn.fetchall("SELECT * FROM positions ORDER BY id DESC LIMIT 50")
        transactions = conn.fetchall("SELECT * FROM transactions ORDER BY id DESC LIMIT 50")
        conn.close()

        payload = {
            "updated_at": utc_now(),
            "database_backend": "supabase-postgresql" if is_postgres() else "sqlite-local",
            "protocol_state": {**(state or {}), "member_count": member_count},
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
    except Exception:
        pass


def get_full_state(user_id: int | None = None, gemini_configured: bool = False) -> dict:
    conn = get_conn()
    proto = conn.fetchone("SELECT * FROM protocol_state WHERE id = 1")
    member_count = conn.scalar("SELECT COUNT(*) FROM users")
    user = _safe_user(conn.fetchone("SELECT * FROM users WHERE id = ?", (user_id,))) if user_id else None

    vaults = conn.fetchall("SELECT * FROM vaults ORDER BY id ASC")
    audits = conn.fetchall("SELECT * FROM audits ORDER BY id DESC LIMIT 40")
    for a in audits:
        try:
            a["red_flags"] = json.loads(a["red_flags"])
        except Exception:
            a["red_flags"] = []

    if user:
        positions = conn.fetchall("SELECT * FROM positions WHERE user_id = ? ORDER BY id DESC", (user["id"],))
        certificates = conn.fetchall("SELECT * FROM certificates WHERE user_id = ? ORDER BY id DESC", (user["id"],))
        voted_verifications = [
            r["target_id"]
            for r in conn.fetchall(
                "SELECT target_id FROM user_votes WHERE user_id = ? AND target_type = 'VERIFICATION'", (user["id"],)
            )
        ]
        voted_proposals = [
            r["target_id"]
            for r in conn.fetchall(
                "SELECT target_id FROM user_votes WHERE user_id = ? AND target_type = 'PROPOSAL'", (user["id"],)
            )
        ]
    else:
        positions = []
        certificates = []
        voted_verifications = []
        voted_proposals = []

    proposals = conn.fetchall("SELECT * FROM proposals ORDER BY id ASC")
    queue_rows = conn.fetchall("SELECT * FROM verification_queue ORDER BY id DESC")
    for q in queue_rows:
        q["notes"] = conn.fetchall("SELECT * FROM verification_notes WHERE queue_id = ? ORDER BY id DESC", (q["id"],))
    transactions = conn.fetchall("SELECT * FROM transactions ORDER BY id DESC LIMIT 50")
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
            "wallet_address": user["wallet_address"] if user else "Connect Wallet",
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
            "database_backend": "Supabase PostgreSQL" if is_postgres() else "Local SQLite",
            "nctr_token_mint": (os.environ.get("NCTR_TOKEN_MINT") or "").strip(),
        },
        "vaults": vaults,
        "positions": positions,
        "audits": audits,
        "certificates": certificates,
        "proposals": proposals,
        "verification_queue": queue_rows,
        "transactions": transactions,
    }


def _require_user(conn: DBConnection, user_id: int) -> dict:
    row = conn.fetchone("SELECT * FROM users WHERE id = ?", (user_id,))
    if not row:
        raise ValueError("Please connect your wallet first.")
    return row


def swap_fiat_to_nctr(user_id: int, amount_nctr: float, wallet_address: str | None = None) -> dict:
    conn = get_conn()
    user = _require_user(conn, user_id)
    proto = conn.fetchone("SELECT * FROM protocol_state WHERE id = 1")

    new_balance = round(user["wallet_balance"] + amount_nctr, 2)
    new_price = round(proto["nctr_price_gbp"] + (amount_nctr / 1000000.0) * 0.05, 4)
    gbp_cost = round(amount_nctr * proto["nctr_price_gbp"], 2)
    tx_hash = make_tx_hash(f"swap:{user_id}:{amount_nctr}")
    now = utc_now()

    conn.execute("UPDATE users SET wallet_balance = ? WHERE id = ?", (new_balance, user_id))
    conn.execute("UPDATE protocol_state SET nctr_price_gbp = ?, updated_at = ? WHERE id = 1", (new_price, now))
    conn.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, ops_nctr, metadata, created_at)
        VALUES (?, ?, 'SWAP', ?, ?, 0, 0, 0, ?, ?)
        """,
        (
            user_id, tx_hash,
            f"{_short_wallet(user['wallet_address'])} swapped £{gbp_cost:.2f} → {int(amount_nctr)} NCTR",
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
    user = _require_user(conn, user_id)
    proto = conn.fetchone("SELECT * FROM protocol_state WHERE id = 1")
    if user["wallet_balance"] < amount_nctr:
        conn.close()
        raise ValueError(f"Insufficient balance: you have {user['wallet_balance']} NCTR available to cash out.")

    gbp_received = round(amount_nctr * proto["nctr_price_gbp"], 2)
    new_balance = round(user["wallet_balance"] - amount_nctr, 2)
    new_cashed = round(user["total_cashed_out_gbp"] + gbp_received, 2)
    tx_hash = make_tx_hash(f"cashout:{user_id}:{amount_nctr}")
    now = utc_now()

    conn.execute("UPDATE users SET wallet_balance = ?, total_cashed_out_gbp = ? WHERE id = ?", (new_balance, new_cashed, user_id))
    conn.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, ops_nctr, metadata, created_at)
        VALUES (?, ?, 'CASH_OUT', ?, ?, 0, 0, 0, ?, ?)
        """,
        (
            user_id, tx_hash,
            f"{_short_wallet(user['wallet_address'])} cashed out {amount_nctr:.2f} NCTR → £{gbp_received:.2f} GBP",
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
    user = _require_user(conn, user_id)
    proto = conn.fetchone("SELECT * FROM protocol_state WHERE id = 1")
    if user["wallet_balance"] < cost_nctr:
        conn.close()
        raise ValueError(f"Insufficient balance: need {cost_nctr} NCTR, have {user['wallet_balance']} NCTR.")

    burn_part = round(cost_nctr * 0.40, 2)
    treasury_part = round(cost_nctr * 0.40, 2)
    ops_part = round(cost_nctr - burn_part - treasury_part, 2)
    new_balance = round(user["wallet_balance"] - cost_nctr, 2)
    new_burned = round(proto["total_burned"] + burn_part, 2)
    new_treasury = round(proto["treasury_balance"] + treasury_part, 2)
    new_ops = round(proto.get("ops_treasury_balance", 7125.0) + ops_part, 2)
    now = utc_now()
    tx_hash = make_tx_hash(f"audit:{user_id}:{result.get('project_name', 'unknown')}")

    conn.execute("UPDATE users SET wallet_balance = ? WHERE id = ?", (new_balance, user_id))
    conn.execute(
        "UPDATE protocol_state SET total_burned = ?, treasury_balance = ?, ops_treasury_balance = ?, updated_at = ? WHERE id = 1",
        (new_burned, new_treasury, new_ops, now),
    )
    audit_id = conn.insert_returning_id(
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
    conn.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, ops_nctr, metadata, created_at)
        VALUES (?, ?, 'AUDIT', ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id, tx_hash,
            f"{_short_wallet(user['wallet_address'])} audited {result.get('project_name', 'Project')} ({result.get('verdict')})",
            -cost_nctr, burn_part, treasury_part, ops_part,
            json.dumps({"audit_id": audit_id, "engine": engine}),
            now,
        ),
    )
    conn.commit()
    audit_row = conn.fetchone("SELECT * FROM audits WHERE id = ?", (audit_id,))
    audit_row["red_flags"] = json.loads(audit_row["red_flags"])
    conn.close()
    sync_history_json()
    return audit_row


def fund_vault(user_id: int, vault_id: int, cert_generator_fn) -> dict:
    conn = get_conn()
    user = _require_user(conn, user_id)
    vault = conn.fetchone("SELECT * FROM vaults WHERE id = ?", (vault_id,))
    if not vault:
        conn.close()
        raise ValueError("Vault not found.")
    proto = conn.fetchone("SELECT * FROM protocol_state WHERE id = 1")
    cost = float(vault["cost_nctr"])
    if user["wallet_balance"] < cost:
        conn.close()
        raise ValueError(f"Token Gate Locked: You need {int(cost)} NCTR to stake in this vault.")

    fee = round(cost * 0.05, 2)
    staked_principal = round(cost - fee, 2)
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

    conn.execute("UPDATE users SET wallet_balance = ? WHERE id = ?", (new_balance, user_id))
    conn.execute(
        "UPDATE protocol_state SET total_burned = ?, treasury_balance = ?, ops_treasury_balance = ?, updated_at = ? WHERE id = 1",
        (new_burned, new_treasury, new_ops, now),
    )
    conn.execute("UPDATE vaults SET funded_nctr = ? WHERE id = ?", (new_funded, vault_id))

    conn.execute(
        """
        INSERT INTO positions (
            user_id, vault_id, vault_name, category, staked_nctr, est_apy,
            accrued_yield_nctr, days_elapsed, cert_code, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?, 'ACTIVE', ?)
        """,
        (user_id, vault_id, vault["name"], vault["category"], staked_principal, float(vault["est_apy"]), cert_code, now),
    )

    cert_id = conn.insert_returning_id(
        """
        INSERT INTO certificates (
            user_id, cert_code, tx_hash, vault_id, vault_name, category, amount_nctr,
            burned_nctr, treasury_nctr, impact_metric, wallet_address,
            file_url, file_path, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id, cert_code, tx_hash, vault_id, vault["name"], vault["category"],
            cost, burn_part, treasury_part, vault["impact_metric"], user["wallet_address"],
            file_info["file_url"], file_info["file_path"], now,
        ),
    )

    conn.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, ops_nctr, metadata, created_at)
        VALUES (?, ?, 'VAULT_STAKE', ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id, tx_hash,
            f"{_short_wallet(user['wallet_address'])} staked {staked_principal:.0f} NCTR in {vault['name']} ({vault['est_apy']}% APY) • {cert_code}",
            -cost, burn_part, treasury_part, ops_part,
            json.dumps({"cert_code": cert_code, "vault_id": vault_id, "est_apy": vault["est_apy"]}),
            now,
        ),
    )

    conn.commit()
    cert = conn.fetchone("SELECT * FROM certificates WHERE id = ?", (cert_id,))
    conn.close()
    sync_history_json()
    return cert


def simulate_yield_days(user_id: int, days: int = 30) -> dict:
    conn = get_conn()
    _require_user(conn, user_id)
    active = conn.fetchall("SELECT * FROM positions WHERE user_id = ? AND status = 'ACTIVE'", (user_id,))
    if not active:
        conn.close()
        raise ValueError("Stake in at least one Impact Vault first to start earning yield.")

    total_added = 0.0
    for p in active:
        daily_rate = (float(p["est_apy"]) / 100.0) / 365.0
        earned = round(float(p["staked_nctr"]) * daily_rate * days, 2)
        total_added += earned
        new_accrued = round(float(p["accrued_yield_nctr"]) + earned, 2)
        conn.execute(
            "UPDATE positions SET accrued_yield_nctr = ?, days_elapsed = days_elapsed + ? WHERE id = ?",
            (new_accrued, days, p["id"]),
        )

    proto = conn.fetchone("SELECT * FROM protocol_state WHERE id = 1")
    price_bump = round(proto["nctr_price_gbp"] * (1 + 0.008 * (days / 30.0)), 4)
    conn.execute("UPDATE protocol_state SET nctr_price_gbp = ?, updated_at = ? WHERE id = 1", (price_bump, utc_now()))
    conn.commit()
    conn.close()
    sync_history_json()
    return {"days": days, "yield_added_nctr": round(total_added, 2), "new_price_gbp": price_bump}


def claim_all_yield(user_id: int) -> dict:
    conn = get_conn()
    user = _require_user(conn, user_id)
    active = conn.fetchall(
        "SELECT * FROM positions WHERE user_id = ? AND status = 'ACTIVE' AND accrued_yield_nctr > 0", (user_id,)
    )
    if not active:
        conn.close()
        raise ValueError("No accrued yield to claim yet. Click 'Simulate +30 Days' to watch rewards accrue!")

    total_yield = round(sum(float(p["accrued_yield_nctr"]) for p in active), 2)
    proto = conn.fetchone("SELECT * FROM protocol_state WHERE id = 1")
    new_balance = round(user["wallet_balance"] + total_yield, 2)
    new_claimed = round(user["total_profit_claimed"] + total_yield, 2)
    tx_hash = make_tx_hash(f"claim:{user_id}:{total_yield}")
    now = utc_now()

    conn.execute("UPDATE positions SET accrued_yield_nctr = 0 WHERE user_id = ? AND status = 'ACTIVE'", (user_id,))
    conn.execute("UPDATE users SET wallet_balance = ?, total_profit_claimed = ? WHERE id = ?", (new_balance, new_claimed, user_id))
    conn.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, ops_nctr, metadata, created_at)
        VALUES (?, ?, 'YIELD_CLAIM', ?, ?, 0, 0, 0, ?, ?)
        """,
        (
            user_id, tx_hash,
            f"{_short_wallet(user['wallet_address'])} claimed +{total_yield:.2f} NCTR yield (≈ £{total_yield * proto['nctr_price_gbp']:.2f})",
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
    user = _require_user(conn, user_id)
    pos = conn.fetchone("SELECT * FROM positions WHERE id = ? AND user_id = ? AND status = 'ACTIVE'", (position_id, user_id))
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

    vault = conn.fetchone("SELECT funded_nctr FROM vaults WHERE id = ?", (pos["vault_id"],))
    new_vault_funded = max(0.0, round(float(vault["funded_nctr"]) - returned_principal, 2)) if vault else 0.0

    conn.execute("UPDATE positions SET status = 'UNSTAKED', accrued_yield_nctr = 0 WHERE id = ?", (position_id,))
    conn.execute("UPDATE vaults SET funded_nctr = ? WHERE id = ?", (new_vault_funded, pos["vault_id"]))
    conn.execute("UPDATE users SET wallet_balance = ?, total_profit_claimed = ? WHERE id = ?", (new_balance, new_claimed, user_id))
    conn.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, ops_nctr, metadata, created_at)
        VALUES (?, ?, 'UNSTAKE', ?, ?, 0, 0, 0, ?, ?)
        """,
        (
            user_id, tx_hash,
            f"{_short_wallet(user['wallet_address'])} unstaked {pos['vault_name']} (+{returned_principal:.0f} principal + {returned_yield:.2f} yield)",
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
    user = _require_user(conn, user_id)
    prop = conn.fetchone("SELECT * FROM proposals WHERE id = ?", (proposal_id,))
    if not prop:
        conn.close()
        raise ValueError("Proposal not found.")

    if conn.fetchone("SELECT id FROM user_votes WHERE user_id = ? AND target_type = 'PROPOSAL' AND target_id = ?", (user_id, proposal_id)):
        conn.close()
        raise ValueError("This wallet has already voted on this DAO grant proposal (1 vote per wallet).")

    if user["wallet_balance"] < vote_cost:
        conn.close()
        raise ValueError(f"Token Gate Locked: Commit {int(vote_cost)} NCTR to vote on treasury grants.")

    proto = conn.fetchone("SELECT * FROM protocol_state WHERE id = 1")
    burn_part = round(vote_cost * 0.40, 2)
    treasury_part = round(vote_cost * 0.40, 2)
    ops_part = round(vote_cost - burn_part - treasury_part, 2)
    new_balance = round(user["wallet_balance"] - vote_cost, 2)
    new_burned = round(proto["total_burned"] + burn_part, 2)
    new_treasury = round(proto["treasury_balance"] + treasury_part, 2)
    new_ops = round(proto.get("ops_treasury_balance", 7125.0) + ops_part, 2)
    now = utc_now()
    tx_hash = make_tx_hash(f"vote:{user_id}:{proposal_id}:{support}")

    conn.execute("UPDATE users SET wallet_balance = ? WHERE id = ?", (new_balance, user_id))
    conn.execute(
        "UPDATE protocol_state SET total_burned = ?, treasury_balance = ?, ops_treasury_balance = ?, updated_at = ? WHERE id = 1",
        (new_burned, new_treasury, new_ops, now),
    )
    conn.execute(
        "INSERT INTO user_votes (user_id, target_type, target_id, support, created_at) VALUES (?, 'PROPOSAL', ?, ?, ?)",
        (user_id, proposal_id, 1 if support else 0, now),
    )
    if support:
        conn.execute("UPDATE proposals SET votes_for = votes_for + 1 WHERE id = ?", (proposal_id,))
    else:
        conn.execute("UPDATE proposals SET votes_against = votes_against + 1 WHERE id = ?", (proposal_id,))

    conn.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, ops_nctr, metadata, created_at)
        VALUES (?, ?, 'GOVERNANCE_VOTE', ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id, tx_hash,
            f"{_short_wallet(user['wallet_address'])} voted {'FOR' if support else 'AGAINST'}: {prop['title']}",
            -vote_cost, burn_part, treasury_part, ops_part,
            json.dumps({"proposal_id": proposal_id, "support": support}),
            now,
        ),
    )
    conn.commit()
    updated = conn.fetchone("SELECT * FROM proposals WHERE id = ?", (proposal_id,))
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
    audit = conn.fetchone("SELECT * FROM audits WHERE id = ?", (audit_id,))
    if not audit:
        conn.close()
        raise ValueError("Audit record not found.")
    if audit["verdict"] != "APPROVED":
        conn.close()
        raise ValueError("Only AI-APPROVED projects can enter Stage 2 Community Verification.")

    existing = conn.fetchone("SELECT * FROM verification_queue WHERE audit_id = ?", (audit_id,))
    if existing:
        conn.close()
        return existing

    now = utc_now()
    qid = conn.insert_returning_id(
        """
        INSERT INTO verification_queue (
            audit_id, project_name, category, location, description,
            cost_nctr, est_apy, impact_metric, vegan_score, pollinator_score,
            planet_score, votes_for, votes_against, quorum_required, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 3, 'PENDING', ?)
        """,
        (
            audit_id, audit["project_name"], category, location, audit["summary"],
            max(25.0, float(cost_nctr)), max(4.0, float(est_apy)), impact_metric,
            audit["vegan_score"], audit["pollinator_score"], audit["planet_impact_score"], now,
        ),
    )
    conn.commit()
    row = conn.fetchone("SELECT * FROM verification_queue WHERE id = ?", (qid,))
    conn.close()
    sync_history_json()
    return row


def vote_verification_candidate(
    user_id: int, queue_id: int, support: bool, field_note: str = "", vote_cost: float = 5.0
) -> dict:
    conn = get_conn()
    user = _require_user(conn, user_id)
    cand = conn.fetchone("SELECT * FROM verification_queue WHERE id = ?", (queue_id,))
    if not cand:
        conn.close()
        raise ValueError("Verification candidate not found.")
    if cand["status"] != "PENDING":
        conn.close()
        raise ValueError(f"This project has already been finalized ({cand['status']}).")

    if conn.fetchone("SELECT id FROM user_votes WHERE user_id = ? AND target_type = 'VERIFICATION' AND target_id = ?", (user_id, queue_id)):
        conn.close()
        raise ValueError("This wallet has already voted on this project (1 vote per wallet).")

    if user["wallet_balance"] < vote_cost:
        conn.close()
        raise ValueError(f"Token Gate Locked: Commit {int(vote_cost)} NCTR skin-in-the-game to vote on verification.")

    proto = conn.fetchone("SELECT * FROM protocol_state WHERE id = 1")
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
        graduated_vault_id = conn.insert_returning_id(
            """
            INSERT INTO vaults (
                slug, category, name, location, description, cost_nctr,
                target_nctr, funded_nctr, impact_metric, est_apy, yield_source,
                vegan_score, pollinator_score, planet_score, source_audit_id, pool_type, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, 'PARTNER', ?)
            """,
            (
                slug, cand["category"], cand["project_name"], cand["location"], cand["description"],
                cand["cost_nctr"], cand["cost_nctr"] * 50, cand["impact_metric"], cand["est_apy"],
                "AI + Community Verified ethical partner revenue & green credit share",
                cand["vegan_score"], cand["pollinator_score"], cand["planet_score"], cand["audit_id"], now,
            ),
        )
        if cand["audit_id"]:
            conn.execute("UPDATE audits SET promoted_vault_id = ? WHERE id = ?", (graduated_vault_id, cand["audit_id"]))
    elif votes_against >= quorum or (total_votes >= quorum and approval_ratio < 0.50):
        new_status = "REJECTED"
        if not support:
            bounty_paid = 15.0
            new_balance = round(new_balance + bounty_paid, 2)

    conn.execute("UPDATE users SET wallet_balance = ? WHERE id = ?", (new_balance, user_id))
    conn.execute(
        "UPDATE protocol_state SET total_burned = ?, treasury_balance = ?, ops_treasury_balance = ?, updated_at = ? WHERE id = 1",
        (new_burned, new_treasury, new_ops, now),
    )
    conn.execute(
        "INSERT INTO user_votes (user_id, target_type, target_id, support, created_at) VALUES (?, 'VERIFICATION', ?, ?, ?)",
        (user_id, queue_id, 1 if support else 0, now),
    )
    conn.execute(
        "UPDATE verification_queue SET votes_for = ?, votes_against = ?, status = ?, graduated_vault_id = ? WHERE id = ?",
        (votes_for, votes_against, new_status, graduated_vault_id, queue_id),
    )

    clean_note = field_note.strip()
    if clean_note:
        conn.execute(
            """
            INSERT INTO verification_notes (queue_id, voter_wallet, support, field_note, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (queue_id, _short_wallet(user["wallet_address"]), 1 if support else 0, clean_note, now),
        )

    tx_title = f"{_short_wallet(user['wallet_address'])} {'VERIFIED' if support else 'FLAGGED'} {cand['project_name']}"
    if new_status == "VERIFIED":
        tx_title += " → GRADUATED TO LIVE VAULT!"
    elif new_status == "REJECTED":
        tx_title += f" → REJECTED (+{int(bounty_paid)} NCTR Whistleblower Bounty)" if bounty_paid else " → REJECTED"

    conn.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, ops_nctr, metadata, created_at)
        VALUES (?, ?, 'COMMUNITY_VERIFY', ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id, tx_hash, tx_title,
            round(-vote_cost + bounty_paid, 2), burn_part, treasury_part, ops_part,
            json.dumps({"queue_id": queue_id, "support": support, "new_status": new_status, "bounty_paid": bounty_paid}),
            now,
        ),
    )

    conn.commit()
    updated = conn.fetchone("SELECT * FROM verification_queue WHERE id = ?", (queue_id,))
    conn.close()
    sync_history_json()
    return {"candidate": updated, "new_status": new_status, "bounty_paid": bounty_paid}


def withdraw_ops_treasury(amount_nctr: float, method: str = "Stripe -> Revolut Business", destination: str = "Founder Operations Account") -> dict:
    conn = get_conn()
    proto = conn.fetchone("SELECT * FROM protocol_state WHERE id = 1")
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

    conn.execute(
        """
        UPDATE protocol_state
        SET ops_treasury_balance = ?, ops_withdrawn_nctr = ?, ops_withdrawn_gbp = ?, updated_at = ?
        WHERE id = 1
        """,
        (new_ops, new_w_nctr, new_w_gbp, now),
    )
    conn.execute(
        """
        INSERT INTO transactions (user_id, tx_hash, tx_type, title, amount_nctr, burned_nctr, treasury_nctr, ops_nctr, metadata, created_at)
        VALUES (0, ?, 'OPS_WITHDRAWAL', ?, ?, 0, 0, ?, ?, ?)
        """,
        (
            tx_hash,
            f"Operations Payout ({method}): {amount_nctr:.0f} NCTR (≈ £{gbp_val:.2f}) → {destination}",
            -amount_nctr, -amount_nctr,
            json.dumps({"method": method, "destination": destination, "gbp_value": gbp_val}),
            now,
        ),
    )
    conn.commit()
    conn.close()
    sync_history_json()
    return {"tx_hash": tx_hash, "amount_nctr": amount_nctr, "gbp_value": gbp_val, "method": method}
