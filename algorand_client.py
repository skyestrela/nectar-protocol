import json
import os
import re
import time
import urllib.request

ALGOD_ENDPOINTS = {
    "testnet": "https://testnet-api.algonode.cloud",
    "mainnet": "https://mainnet-api.algonode.cloud",
}

EXPLORER_BASE = {
    "testnet": "https://lora.algokit.io/testnet",
    "mainnet": "https://lora.algokit.io/mainnet",
}

_ASSET_CACHE = {"ts": 0.0, "data": None}


def get_config() -> dict:
    network = (os.environ.get("ALGORAND_NETWORK") or "testnet").strip().lower()
    if network not in ALGOD_ENDPOINTS:
        network = "testnet"
    asset_id_str = (os.environ.get("NCTR_ASSET_ID") or "777493366").strip()
    asset_id = int(asset_id_str) if asset_id_str.isdigit() else 777493366
    return {
        "network": network,
        "asset_id": asset_id,
        "algod_url": ALGOD_ENDPOINTS[network],
        "explorer_url": f"{EXPLORER_BASE[network]}/asset/{asset_id}",
    }


def is_algorand_address(addr: str) -> bool:
    return bool(re.match(r"^[A-Z2-7]{58}$", (addr or "").strip()))


def _get_json(url: str, timeout: float = 3.5) -> dict | None:
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "NECTAR-Protocol/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def get_asset_summary() -> dict:
    cfg = get_config()
    now = time.time()
    if _ASSET_CACHE["data"] and (now - _ASSET_CACHE["ts"] < 300):
        return _ASSET_CACHE["data"]

    raw = _get_json(f"{cfg['algod_url']}/v2/assets/{cfg['asset_id']}")
    params = (raw or {}).get("params", {}) if isinstance(raw, dict) else {}
    decimals = int(params.get("decimals", 6)) if params else 6
    total_raw = int(params.get("total", 10_000_000 * (10 ** decimals))) if params else 10_000_000 * (10 ** decimals)

    summary = {
        "network": cfg["network"],
        "asset_id": cfg["asset_id"],
        "explorer_url": cfg["explorer_url"],
        "verified_onchain": bool(params),
        "unit_name": params.get("unit-name", "NCTR"),
        "asset_name": params.get("name", "NECTAR Protocol"),
        "decimals": decimals,
        "total_supply": total_raw / (10 ** decimals),
        "creator": params.get("creator", ""),
    }
    _ASSET_CACHE["ts"] = now
    _ASSET_CACHE["data"] = summary
    return summary


def get_wallet_onchain_balances(wallet_address: str) -> dict:
    addr = (wallet_address or "").strip()
    if not is_algorand_address(addr):
        return {"is_algorand": False, "onchain_nctr": None, "onchain_algo": None}

    cfg = get_config()
    raw = _get_json(f"{cfg['algod_url']}/v2/accounts/{addr}")
    if not raw or not isinstance(raw, dict):
        return {"is_algorand": True, "onchain_nctr": 0.0, "onchain_algo": 0.0}

    algo_bal = round(int(raw.get("amount", 0)) / 1_000_000, 4)
    nctr_bal = 0.0
    asset_summary = get_asset_summary()
    decimals = asset_summary.get("decimals", 6)

    for holding in raw.get("assets", []):
        if int(holding.get("asset-id", 0)) == cfg["asset_id"]:
            nctr_bal = round(int(holding.get("amount", 0)) / (10 ** decimals), 4)
            break

    return {
        "is_algorand": True,
        "onchain_nctr": nctr_bal,
        "onchain_algo": algo_bal,
        "account_explorer_url": f"{EXPLORER_BASE[cfg['network']]}/account/{addr}",
    }
