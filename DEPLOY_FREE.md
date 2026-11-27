# NECTAR Protocol ($NCTR) — £0 Free Public Launch Guide

This project is configured to deploy publicly on the internet for **£0** (no credit card required).

## Step 1: Get Your Free Gemini 2.5 Flash API Key (£0)
1. Go to [https://aistudio.google.com/](https://aistudio.google.com/) and sign in with your Google account.
2. Click **Get API key** -> **Create API key** (do **not** attach a billing account — stay on the Free Tier).
3. Copy your `AIzaSy...` key.

## Step 2: Push Code to a Free GitHub Repository (£0)
In this folder (`nectar-protocol`), run:
```bash
git init
git add .
git commit -m "Initial NECTAR Protocol multi-user public launch"
gh auth login
gh repo create nectar-protocol --public --source=. --push
```

## Step 3: Deploy Publicly on Render.com Free Tier (£0, No Card Needed)
1. Create a free account at [https://render.com](https://render.com) using your GitHub account.
2. Click **New +** -> **Blueprint** (or **Web Service**) and select your `nectar-protocol` repository.
3. Render automatically reads `render.yaml` (`plan: free`, `gunicorn app:app`).
4. Paste your `GEMINI_API_KEY` into the Environment Variables section and click **Deploy**.
5. Within ~2 minutes, your live public HTTPS link (e.g., `https://nectar-protocol.onrender.com`) is ready to share with anyone!

> **Note on Render Free Tier Persistence:** Render's free web service uses ephemeral disk across redeploys. When your community grows, you can point `DATABASE_URL` to a free hosted Postgres database (e.g., **Supabase Free Tier** or **Neon.tech Free Tier**, both £0) so community data persists across every redeploy.

## Step 4: Optional £0 Token Launch (When Ready for Live Trading)
- **Zero-Upfront Bonding Curve (Solana):** Launch `$NCTR` on **Pump.fun** (£0 upfront liquidity — early buyers fund the bonding curve automatically).
- **Carbon-Negative Testnet First (Algorand):** Create an Algorand Standard Asset (ASA) on Algorand Testnet using free faucet ALGO to test live on-chain transfers before mainnet.
