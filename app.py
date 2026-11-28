import os
import secrets
import socket
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session

import algorand_client
import auditor
import certificates
import db

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

RUNTIME_GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

db.init_db()


def find_available_port(start_port: int = 5050, max_tries: int = 50) -> int:
    for port in range(start_port, start_port + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No available port found in range.")


def current_user_id() -> int | None:
    uid = session.get("user_id")
    return int(uid) if uid else None


def require_auth():
    uid = current_user_id()
    if not uid or not db.get_user(uid):
        session.pop("user_id", None)
        return None
    return uid


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/litepaper")
def litepaper():
    return render_template("litepaper.html")


@app.route("/admin")
def admin_page():
    return render_template("admin.html")


def is_admin() -> bool:
    return bool(session.get("is_admin"))


@app.route("/api/admin/login", methods=["POST"])
def api_admin_login():
    data = request.get_json() or {}
    expected = (os.environ.get("ADMIN_PASSWORD") or os.environ.get("ADMIN_PIN") or "nectar-admin").strip()
    provided = (data.get("password") or "").strip()
    if not provided or provided != expected:
        return jsonify({"error": "Invalid Founder Admin password."}), 401
    session["is_admin"] = True
    full = db.get_full_state(user_id=require_auth(), gemini_configured=bool(RUNTIME_GEMINI_KEY))
    return jsonify({"authenticated": True, "members": db.list_users(), **full})


@app.route("/api/admin/logout", methods=["POST"])
def api_admin_logout():
    session.pop("is_admin", None)
    return jsonify({"authenticated": False})


@app.route("/api/admin/state", methods=["GET"])
def api_admin_state():
    if not is_admin():
        return jsonify({"authenticated": False}), 401
    full = db.get_full_state(user_id=require_auth(), gemini_configured=bool(RUNTIME_GEMINI_KEY))
    return jsonify({"authenticated": True, "members": db.list_users(), **full})


@app.route("/api/ops/withdraw", methods=["POST"])
def api_ops_withdraw():
    if not is_admin():
        return jsonify({"error": "Founder Admin login required at /admin."}), 403
    data = request.get_json() or {}
    try:
        amount = float(data.get("amount_nctr", 0))
        method = (data.get("method") or "Stripe -> Revolut / UK Bank").strip()
        destination = (data.get("destination") or "Founder Business Account").strip()
        payout = db.withdraw_ops_treasury(amount, method=method, destination=destination)
        full = db.get_full_state(user_id=require_auth(), gemini_configured=bool(RUNTIME_GEMINI_KEY))
        return jsonify({"payout": payout, "members": db.list_users(), **full})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/health", methods=["GET"])
def api_health():
    return jsonify({"ok": True, "service": "nectar-protocol"})


def build_state_response(uid: int | None) -> dict:
    full = db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))
    algo_asset = algorand_client.get_asset_summary()
    wallet_addr = (full.get("user") or {}).get("wallet_address", "")
    wallet_chain = algorand_client.get_wallet_onchain_balances(wallet_addr)
    full["algorand"] = {**algo_asset, **wallet_chain}
    return full


@app.route("/api/state", methods=["GET"])
def api_state():
    uid = require_auth()
    return jsonify(build_state_response(uid))


@app.route("/api/history", methods=["GET"])
def api_history():
    uid = require_auth()
    full = db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))
    return jsonify(
        {
            "positions": full["positions"],
            "audits": full["audits"],
            "certificates": full["certificates"],
            "transactions": full["transactions"],
        }
    )


@app.route("/api/auth/wallet", methods=["POST"])
def api_wallet_login():
    data = request.get_json() or {}
    try:
        user, is_new = db.login_with_wallet(data.get("wallet_address", ""))
        session["user_id"] = user["id"]
        return jsonify({"is_new": is_new, **build_state_response(user["id"])})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/auth/register", methods=["POST"])
def api_register():
    data = request.get_json() or {}
    try:
        user = db.register_user(data.get("username", ""), data.get("password", ""))
        session["user_id"] = user["id"]
        return jsonify(db.get_full_state(user_id=user["id"], gemini_configured=bool(RUNTIME_GEMINI_KEY)))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json() or {}
    try:
        user = db.authenticate_user(data.get("username", ""), data.get("password", ""))
        session["user_id"] = user["id"]
        return jsonify(db.get_full_state(user_id=user["id"], gemini_configured=bool(RUNTIME_GEMINI_KEY)))
    except ValueError as e:
        return jsonify({"error": str(e)}), 401


@app.route("/api/auth/logout", methods=["POST"])
def api_logout():
    session.pop("user_id", None)
    return jsonify(db.get_full_state(user_id=None, gemini_configured=bool(RUNTIME_GEMINI_KEY)))


@app.route("/api/config/gemini-key", methods=["POST"])
def api_set_gemini_key():
    global RUNTIME_GEMINI_KEY
    if not is_admin():
        return jsonify({"error": "Founder Admin login required at /admin."}), 403
    data = request.get_json() or {}
    RUNTIME_GEMINI_KEY = (data.get("api_key") or "").strip()
    return jsonify({"ok": True, "gemini_configured": bool(RUNTIME_GEMINI_KEY)})


@app.route("/api/wallet/connect", methods=["POST"])
def api_connect_wallet():
    uid = require_auth()
    if not uid:
        return jsonify({"error": "Please sign in or join first to link a Phantom wallet."}), 401
    data = request.get_json() or {}
    address = (data.get("wallet_address") or "").strip()
    if not address:
        return jsonify({"error": "Wallet address required"}), 400
    db.set_wallet_address(uid, address)
    return jsonify(db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY)))


@app.route("/api/swap", methods=["POST"])
def api_swap():
    uid = require_auth()
    if not uid:
        return jsonify({"error": "Please sign in or create a free member account to acquire $NCTR."}), 401
    data = request.get_json() or {}
    try:
        amount = float(data.get("amount_nctr", 500))
        if amount <= 0 or amount > 100000:
            raise ValueError("Swap amount must be between 1 and 100,000 NCTR.")
        swap_res = db.swap_fiat_to_nctr(uid, amount, data.get("wallet_address"))
        return jsonify({"swap": swap_res, **db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/swap/sell", methods=["POST"])
def api_swap_sell():
    uid = require_auth()
    if not uid:
        return jsonify({"error": "Please sign in first."}), 401
    data = request.get_json() or {}
    try:
        amount = float(data.get("amount_nctr", 0))
        if amount <= 0:
            raise ValueError("Enter a positive $NCTR amount to cash out.")
        res = db.sell_nctr_to_fiat(uid, amount)
        return jsonify({"cashout": res, **db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/audit", methods=["POST"])
def api_audit():
    uid = require_auth()
    if not uid:
        return jsonify({"error": "Please join or sign in (free — includes 100 NCTR starter grant!) to run AI Ethical Audits."}), 401
    data = request.get_json() or {}
    description = (data.get("description") or "").strip()
    if len(description) < 12:
        return jsonify({"error": "Please enter a fuller company or project description (at least 12 characters)."}), 400

    try:
        current = db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))
        if current["state"]["wallet_balance"] < 25:
            return jsonify({"error": "Token Gate Locked: You need at least 25 NCTR to run an AI Ethical Audit."}), 402

        result, engine = auditor.run_ethical_audit(description, api_key=RUNTIME_GEMINI_KEY)
        audit_row = db.record_audit(uid, description, result, engine, cost_nctr=25.0)
        return jsonify({"audit": audit_row, **db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/vaults/<int:vault_id>/fund", methods=["POST"])
def api_fund_vault(vault_id: int):
    uid = require_auth()
    if not uid:
        return jsonify({"error": "Please join or sign in (free — includes 100 NCTR starter grant!) to stake in Yield Vaults."}), 401
    try:
        cert = db.fund_vault(uid, vault_id, certificates.generate_impact_certificate_svg)
        return jsonify({"certificate": cert, **db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))})
    except ValueError as e:
        return jsonify({"error": str(e)}), 402


@app.route("/api/positions/simulate", methods=["POST"])
def api_simulate_yield():
    uid = require_auth()
    if not uid:
        return jsonify({"error": "Please sign in to simulate yield on your staked positions."}), 401
    data = request.get_json() or {}
    days = int(data.get("days", 30))
    try:
        sim = db.simulate_yield_days(uid, days=max(1, min(365, days)))
        return jsonify({"simulation": sim, **db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/positions/claim", methods=["POST"])
def api_claim_yield():
    uid = require_auth()
    if not uid:
        return jsonify({"error": "Please sign in to claim yield."}), 401
    try:
        claim = db.claim_all_yield(uid)
        return jsonify({"claim": claim, **db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/positions/<int:position_id>/unstake", methods=["POST"])
def api_unstake(position_id: int):
    uid = require_auth()
    if not uid:
        return jsonify({"error": "Please sign in first."}), 401
    try:
        res = db.unstake_position(uid, position_id)
        return jsonify({"unstake": res, **db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/proposals/<int:proposal_id>/vote", methods=["POST"])
def api_vote_proposal(proposal_id: int):
    uid = require_auth()
    if not uid:
        return jsonify({"error": "Please join or sign in to vote on Pollinator Treasury DAO grants."}), 401
    data = request.get_json() or {}
    support = bool(data.get("support", True))
    try:
        proposal = db.vote_proposal(uid, proposal_id, support=support, vote_cost=10.0)
        return jsonify({"proposal": proposal, **db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))})
    except ValueError as e:
        status = 409 if "already voted" in str(e).lower() else 402
        return jsonify({"error": str(e)}), status


@app.route("/api/verification/submit", methods=["POST"])
def api_verification_submit():
    uid = require_auth()
    if not uid:
        return jsonify({"error": "Please sign in to submit projects to Community Verification."}), 401
    data = request.get_json() or {}
    try:
        audit_id = int(data.get("audit_id", 0))
        cand = db.submit_audit_to_verification(
            audit_id=audit_id,
            category=(data.get("category") or "COMMUNITY VERIFIED").strip(),
            location=(data.get("location") or "AI Pre-Screened Eco Project").strip(),
            cost_nctr=float(data.get("cost_nctr", 100)),
            est_apy=float(data.get("est_apy", 9.2)),
            impact_metric=(data.get("impact_metric") or "Verified 100% vegan & pollinator-safe impact unit").strip(),
        )
        return jsonify({"candidate": cand, **db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/verification/<int:queue_id>/vote", methods=["POST"])
def api_verification_vote(queue_id: int):
    uid = require_auth()
    if not uid:
        return jsonify({"error": "Please join or sign in (free — includes 100 NCTR starter grant!) to vote on verification."}), 401
    data = request.get_json() or {}
    support = bool(data.get("support", True))
    field_note = (data.get("field_note") or "").strip()
    try:
        res = db.vote_verification_candidate(uid, queue_id, support=support, field_note=field_note, vote_cost=5.0)
        return jsonify({"verification": res, **db.get_full_state(user_id=uid, gemini_configured=bool(RUNTIME_GEMINI_KEY))})
    except ValueError as e:
        status = 409 if "already voted" in str(e).lower() else 402
        return jsonify({"error": str(e)}), status


if __name__ == "__main__":
    if os.environ.get("RENDER") or os.environ.get("PORT"):
        port = int(os.environ.get("PORT", "5050"))
        app.run(host="0.0.0.0", port=port, debug=False)
    else:
        active_port = find_available_port(5050)
        url = f"http://127.0.0.1:{active_port}"
        print("=" * 64)
        print("  NECTAR PROTOCOL ($NCTR) — Multi-User Community Platform")
        print(f"  Active URL : {url}")
        print(f"  AI Engine  : {'Gemini 2.5 Flash (LIVE)' if RUNTIME_GEMINI_KEY else 'Built-in Ethical Charter Engine (Demo Mode)'}")
        print(f"  Database   : {db.DB_PATH}")
        print("=" * 64)
        app.run(host="127.0.0.1", port=active_port, debug=False)
