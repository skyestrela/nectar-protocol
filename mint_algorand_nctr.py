import getpass
import os
import sys
from algosdk import account, mnemonic
from algosdk.transaction import AssetConfigTxn, wait_for_confirmation
from algosdk.v2client import algod

ALGOD_ENDPOINTS = {
    "testnet": "https://testnet-api.algonode.cloud",
    "mainnet": "https://mainnet-api.algonode.cloud",
}

EXPLORER_BASE = {
    "testnet": "https://lora.algokit.io/testnet",
    "mainnet": "https://lora.algokit.io/mainnet",
}


def main():
    print("=" * 64)
    print("  NECTAR PROTOCOL ($NCTR) — Algorand ASA Token Minter")
    print("=" * 64)

    net = input("Select network [testnet / mainnet] (default: testnet): ").strip().lower() or "testnet"
    if net not in ALGOD_ENDPOINTS:
        print("Invalid network. Choose 'testnet' or 'mainnet'.")
        sys.exit(1)

    print(f"\nConnecting to Algorand {net.upper()} via AlgoNode (free public node)...")
    client = algod.AlgodClient("", ALGOD_ENDPOINTS[net])

    print("\nPaste your 25-word Pera Wallet recovery phrase (input is hidden for security):")
    phrase = getpass.getpass("25-word mnemonic: ").strip()
    try:
        private_key = mnemonic.to_private_key(phrase)
        sender = account.address_from_private_key(private_key)
    except Exception as exc:
        print(f"\nError: Invalid 25-word recovery phrase ({exc}).")
        sys.exit(1)

    info = client.account_info(sender)
    algo_balance = info.get("amount", 0) / 1_000_000
    print(f"\nWallet Address : {sender}")
    print(f"ALGO Balance   : {algo_balance:.4f} ALGO ({net.upper()})")

    if algo_balance < 0.25:
        print("\nInsufficient ALGO balance! You need at least 0.25 ALGO to mint an ASA.")
        if net == "testnet":
            print("Fund your TestNet wallet for free at: https://lora.algokit.io/testnet/fund")
        sys.exit(1)

    print("\nToken Parameters:")
    print("  Asset Name   : NECTAR Protocol")
    print("  Unit Name    : NCTR")
    print("  Total Supply : 10,000,000 NCTR (6 decimals)")
    print("  URL          : https://nectar-protocol-yd9r.onrender.com")
    print("  Clawback     : Disabled (Trustless)")
    print("  Freeze       : Disabled (Trustless)")

    confirm = input(f"\nMint NECTAR Protocol ($NCTR) on Algorand {net.upper()} now? [y/N]: ").strip().lower()
    if confirm != "y":
        print("Cancelled.")
        sys.exit(0)

    params = client.suggested_params()
    txn = AssetConfigTxn(
        sender=sender,
        sp=params,
        total=10_000_000 * (10 ** 6),  # 10,000,000 NCTR with 6 decimals
        decimals=6,
        default_frozen=False,
        unit_name="NCTR",
        asset_name="NECTAR Protocol",
        manager=sender,
        reserve=sender,
        freeze=None,
        clawback=None,
        strict_empty_address_check=False,
        url="https://nectar-protocol-yd9r.onrender.com",
        note=b"NECTAR Protocol ($NCTR) - 100% Vegan & Pollinator-Safe Ethical Impact Utility Token",
    )

    signed_txn = txn.sign(private_key)
    txid = client.send_transaction(signed_txn)
    print(f"\nTransaction submitted! TxID: {txid}")
    print("Waiting for Algorand block confirmation (~4 seconds)...")

    confirmed = wait_for_confirmation(client, txid, 4)
    asset_id = confirmed["asset-index"]

    print("\n" + "=" * 64)
    print(f"  SUCCESS! NECTAR Protocol ($NCTR) MINTED ON ALGORAND {net.upper()}!")
    print(f"  Asset ID     : {asset_id}")
    print(f"  Explorer URL : {EXPLORER_BASE[net]}/asset/{asset_id}")
    print(f"  Creator      : {sender}")
    print("=" * 64)
    print("\nNext step: Paste your Asset ID into Render Environment Variables as:")
    print(f"  ALGORAND_NETWORK={net}")
    print(f"  NCTR_ASSET_ID={asset_id}")


if __name__ == "__main__":
    main()
