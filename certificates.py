import html
import os
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CERT_DIR = os.path.join(BASE_DIR, "static", "generated", "certificates")


def _esc(val: str) -> str:
    return html.escape(str(val or ""), quote=True)


def generate_impact_certificate_svg(
    cert_code: str,
    tx_hash: str,
    vault_name: str,
    category: str,
    location: str,
    amount_nctr: float,
    burned_nctr: float,
    treasury_nctr: float,
    impact_metric: str,
    wallet_address: str,
    vegan_score: int,
    pollinator_score: int,
    planet_score: int,
    issued_at: str,
) -> dict:
    os.makedirs(CERT_DIR, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"{cert_code}_{ts}.svg"
    file_path = os.path.join(CERT_DIR, filename)
    file_url = f"/static/generated/certificates/{filename}"

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="960" height="580" viewBox="0 0 960 580">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#06221b"/>
      <stop offset="55%" stop-color="#0a1612"/>
      <stop offset="100%" stop-color="#191308"/>
    </linearGradient>
    <linearGradient id="goldGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#fbbf24"/>
      <stop offset="50%" stop-color="#f59e0b"/>
      <stop offset="100%" stop-color="#34d399"/>
    </linearGradient>
    <pattern id="hexPattern" width="48" height="42" patternUnits="userSpaceOnUse">
      <path d="M24 0 L48 12 L48 30 L24 42 L0 30 L0 12 Z" fill="none" stroke="#10b981" stroke-opacity="0.07" stroke-width="1"/>
    </pattern>
  </defs>

  <rect width="960" height="580" rx="28" fill="url(#bgGrad)"/>
  <rect width="960" height="580" rx="28" fill="url(#hexPattern)"/>
  <rect x="18" y="18" width="924" height="544" rx="20" fill="none" stroke="url(#goldGrad)" stroke-width="2" stroke-opacity="0.65"/>

  <!-- Header -->
  <text x="54" y="72" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="13" font-weight="700" letter-spacing="3.5" fill="#34d399">NECTAR PROTOCOL • ON-CHAIN IMPACT CERTIFICATE</text>
  <rect x="730" y="44" width="176" height="36" rx="18" fill="#fbbf24" fill-opacity="0.14" stroke="#fbbf24" stroke-opacity="0.5"/>
  <text x="818" y="67" text-anchor="middle" font-family="Consolas, monospace" font-size="15" font-weight="700" fill="#fbbf24">{_esc(cert_code)}</text>

  <!-- Category pill -->
  <rect x="54" y="102" width="210" height="28" rx="14" fill="#10b981" fill-opacity="0.16" stroke="#10b981" stroke-opacity="0.4"/>
  <text x="159" y="121" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="12" font-weight="700" letter-spacing="1.4" fill="#6ee7b7">{_esc(category)}</text>

  <!-- Vault Title -->
  <text x="54" y="176" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="32" font-weight="800" fill="#ffffff">{_esc(vault_name[:46])}</text>
  <text x="54" y="208" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="15" fill="#a8a29e">{_esc(location)} • Verified 100% Vegan &amp; Pollinator-Safe</text>

  <!-- Impact Outcome Box -->
  <rect x="54" y="236" width="852" height="74" rx="14" fill="#0d261f" stroke="#10b981" stroke-opacity="0.3"/>
  <text x="74" y="264" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="700" letter-spacing="2" fill="#34d399">VERIFIED ECOLOGICAL OUTCOME</text>
  <text x="74" y="292" font-family="Segoe UI, Arial, sans-serif" font-size="18" font-weight="600" fill="#f5f5f4">{_esc(impact_metric[:78])}</text>

  <!-- Score Badges -->
  <g transform="translate(54, 336)">
    <rect width="196" height="84" rx="14" fill="#141816" stroke="#292524"/>
    <text x="98" y="28" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="700" letter-spacing="1.5" fill="#a8a29e">VEGAN ETHICS</text>
    <text x="98" y="64" text-anchor="middle" font-family="Consolas, monospace" font-size="28" font-weight="700" fill="#34d399">{vegan_score}/100</text>
  </g>
  <g transform="translate(272, 336)">
    <rect width="196" height="84" rx="14" fill="#141816" stroke="#292524"/>
    <text x="98" y="28" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="700" letter-spacing="1.5" fill="#a8a29e">BEE &amp; POLLINATOR</text>
    <text x="98" y="64" text-anchor="middle" font-family="Consolas, monospace" font-size="28" font-weight="700" fill="#fbbf24">{pollinator_score}/100</text>
  </g>
  <g transform="translate(490, 336)">
    <rect width="196" height="84" rx="14" fill="#141816" stroke="#292524"/>
    <text x="98" y="28" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="700" letter-spacing="1.5" fill="#a8a29e">PLANET IMPACT</text>
    <text x="98" y="64" text-anchor="middle" font-family="Consolas, monospace" font-size="28" font-weight="700" fill="#38bdf8">{planet_score}/100</text>
  </g>
  <g transform="translate(708, 336)">
    <rect width="198" height="84" rx="14" fill="#1c160b" stroke="#f59e0b" stroke-opacity="0.45"/>
    <text x="99" y="28" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="700" letter-spacing="1.5" fill="#fcd34d">ALLOCATION</text>
    <text x="99" y="64" text-anchor="middle" font-family="Consolas, monospace" font-size="26" font-weight="700" fill="#fbbf24">{amount_nctr:.0f} NCTR</text>
  </g>

  <!-- Footer Metadata -->
  <line x1="54" y1="452" x2="906" y2="452" stroke="#292524" stroke-width="1"/>
  <text x="54" y="482" font-family="Consolas, monospace" font-size="12" fill="#a8a29e">HOLDER: {_esc(wallet_address)}</text>
  <text x="54" y="504" font-family="Consolas, monospace" font-size="12" fill="#a8a29e">TX HASH: {_esc(tx_hash)}  |  ISSUED: {_esc(issued_at)}</text>
  <text x="54" y="528" font-family="Segoe UI, Arial, sans-serif" font-size="12" fill="#78716c">Fee Sink: {burned_nctr:.2f} NCTR permanently burned • {treasury_nctr:.2f} NCTR routed to Pollinator Treasury</text>

  <text x="906" y="510" text-anchor="end" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="700" fill="#34d399">AI-AUDITED • ZERO EXPLOITATION</text>
</svg>
"""

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(svg)

    return {"file_path": file_path, "file_url": file_url, "filename": filename}
