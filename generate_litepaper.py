import os
import pymupdf

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_PDF = os.path.join(BASE_DIR, "static", "NECTAR_Protocol_Litepaper.pdf")

HTML_DOC = """
<!DOCTYPE html>
<html>
<head>
<style>
  body {
    font-family: Helvetica, Arial, sans-serif;
    color: #1c1917;
    font-size: 10.5pt;
    line-height: 1.5;
  }
  .cover {
    background-color: #06221b;
    color: #f5f5f4;
    padding: 28px 26px;
    border-radius: 12px;
    margin-bottom: 18px;
  }
  .badge {
    color: #fbbf24;
    font-size: 9pt;
    font-weight: bold;
    letter-spacing: 1.5px;
    text-transform: uppercase;
  }
  .cover h1 {
    font-size: 24pt;
    margin: 8px 0 6px 0;
    color: #ffffff;
  }
  .cover p {
    color: #d6d3d1;
    font-size: 11pt;
    margin: 0;
  }
  h2 {
    color: #065f46;
    font-size: 14pt;
    border-bottom: 1.5px solid #10b981;
    padding-bottom: 4px;
    margin-top: 18px;
    margin-bottom: 8px;
  }
  h3 {
    color: #0f766e;
    font-size: 11.5pt;
    margin-top: 12px;
    margin-bottom: 4px;
  }
  .callout {
    background-color: #ecfdf5;
    border-left: 4px solid #10b981;
    padding: 10px 14px;
    margin: 10px 0;
  }
  .warn {
    background-color: #fffbeb;
    border-left: 4px solid #f59e0b;
    padding: 10px 14px;
    margin: 10px 0;
    font-size: 9.5pt;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 10px 0 14px 0;
    font-size: 9.5pt;
  }
  th {
    background-color: #064e3b;
    color: #ffffff;
    text-align: left;
    padding: 7px 9px;
  }
  td {
    border: 1px solid #d6d3d1;
    padding: 7px 9px;
    vertical-align: top;
  }
  ul {
    margin: 6px 0 10px 0;
    padding-left: 18px;
  }
  li {
    margin-bottom: 4px;
  }
  .footer-note {
    margin-top: 16px;
    font-size: 8.5pt;
    color: #57534e;
    border-top: 1px solid #d6d3d1;
    padding-top: 8px;
  }
</style>
</head>
<body>

<div class="cover">
  <div class="badge">NECTAR PROTOCOL ($NCTR) • PLAIN-ENGLISH LITEPAPER v1.0</div>
  <h1>Ethical Plant-Based Impact &amp; Real-World Green Yield</h1>
  <p>A simple guide to how $NCTR works, how members earn real ecological rewards, how greenwashing is blocked, and how the protocol stays transparent and legally compliant.</p>
</div>

<h2>1. Why NECTAR Protocol Exists</h2>
<p>
  Most mainstream "ESG" and green funds still include dairy conglomerates, single-use plastic polluters, and agrochemical makers that spray bee-lethal neonicotinoids—simply because those corporations put solar panels on a warehouse roof.
</p>
<p>
  <strong>NECTAR Protocol ($NCTR)</strong> fixes this with a non-negotiable ethical charter enforced by both <strong>Gemini AI</strong> and <strong>human community verification</strong>:
</p>
<ul>
  <li><strong>100% Strict Vegan:</strong> Zero animal agriculture, dairy, meat, eggs, leather, wool, silk, or animal testing.</li>
  <li><strong>Bee &amp; Pollinator-Safe:</strong> Zero neonicotinoids, toxic synthetic pesticides, or habitat destruction. Cruelty-free wild bee conservation and native wildflower sanctuaries are actively funded.</li>
  <li><strong>Planet &amp; People Positive:</strong> Verified clean energy, regenerative stock-free agriculture, soil carbon restoration, and zero plastic greenwashing.</li>
</ul>

<h2>2. How It Works in Plain English (What Happens to Your £100?)</h2>
<div class="callout">
  <strong>Staking — Not Donating:</strong> When you participate in a NECTAR Yield Vault, you do <em>not</em> give your money away. 95% of your $NCTR stays staked as your liquid principal (unstake anytime) while earning real-world ecological yield, and 5% powers the transparent 40/40/20 protocol fee loop.
</div>

<table>
  <tr>
    <th>Step</th>
    <th>What You Do</th>
    <th>What Happens Behind the Scenes</th>
  </tr>
  <tr>
    <td><strong>1. Join Free</strong></td>
    <td>Create a member account (or link a Phantom wallet).</td>
    <td>Receive a 100 NCTR Founding Member starter grant to test voting, auditing, and staking immediately.</td>
  </tr>
  <tr>
    <td><strong>2. Acquire $NCTR</strong></td>
    <td>Swap £ GBP (or crypto) into $NCTR.</td>
    <td>$NCTR is the sole utility key to access AI ethical audits, Yield Vaults, and governance voting.</td>
  </tr>
  <tr>
    <td><strong>3. Stake in Vaults</strong></td>
    <td>Choose a Day-1 Autonomous Pool or a Verified Partner Vault.</td>
    <td>95% becomes your active yield-earning principal; 5% fee splits 40% Burn / 40% Pollinator Treasury / 20% Operations. You also mint a permanent SVG Impact Certificate.</td>
  </tr>
  <tr>
    <td><strong>4. Earn &amp; Cash Out</strong></td>
    <td>Claim accrued yield or unstake principal anytime.</td>
    <td>Yield comes from real-world clean electricity sales, organic harvest off-take, and biodiversity credits. Convert $NCTR back to £ GBP anytime.</td>
  </tr>
</table>

<h2>3. Day-1 Autonomous Pools (Zero-Partner Cold-Start Solution)</h2>
<p>
  NECTAR Protocol does not need to wait for external companies to register before members can participate and earn:
</p>
<ul>
  <li><strong>NECTAR Genesis Fee-Share Pool (8.4% Est. APY):</strong> Backed directly by protocol swap, AI audit, and settlement fees—zero external dependency.</li>
  <li><strong>Open-Market Solar &amp; Pollinator Credit Basket (9.1% Est. APY):</strong> Automatically allocates into publicly verified Renewable Energy Certificates (RECs) and open-registry biodiversity credits.</li>
  <li><strong>Verified Partner Vaults (7.2% – 11.4% Est. APY):</strong> Stock-free organic farms, community agrivoltaic solar grids, and wild bee sanctuaries that pass our 2-Stage Verification Gate.</li>
</ul>

<h2>4. Transparent Tokenomics &amp; The 40 / 40 / 20 Fee Split</h2>
<p>
  Total Initial Supply: <strong>10,000,000 $NCTR</strong> (fixed cap — no unlimited printing). Every AI Ethical Audit (25 NCTR), Vault Stake Fee (5%), and Governance Vote Fee splits automatically and transparently:
</p>
<table>
  <tr>
    <th>Allocation</th>
    <th>Share of Fees</th>
    <th>Purpose</th>
  </tr>
  <tr>
    <td><strong>Permanent Supply Burn</strong></td>
    <td><strong>40%</strong></td>
    <td>Permanently destroyed from circulation. As platform usage grows, circulating supply shrinks, supporting long-term token scarcity.</td>
  </tr>
  <tr>
    <td><strong>Pollinator &amp; Rewilding Treasury</strong></td>
    <td><strong>40%</strong></td>
    <td>Held in the community-governed DAO pool. $NCTR members vote on grants for wild bee sanctuaries, pesticide testing kits, and vegan farm transitions.</td>
  </tr>
  <tr>
    <td><strong>Operations &amp; Founder Treasury</strong></td>
    <td><strong>20%</strong></td>
    <td>Funds hosting, Gemini AI infrastructure, security, legal compliance, community growth, and sustainable founder operations—logged transparently on the ledger.</td>
  </tr>
</table>

<h2>5. 2-Stage Anti-Greenwashing Verification (AI + Human Ground-Truth)</h2>
<p>
  AI alone can miss offline local realities, and humans alone can be overwhelmed by volume. NECTAR combines both:
</p>
<ul>
  <li><strong>Stage 1 — Gemini AI Ethical Screener (Burden of Proof):</strong> Screens companies against our strict charter and corporate polluter watchlist. Major plastic/dairy/agrochemical polluters score near 0/100 and are logged publicly in the <em>Rejected &amp; Flagged Registry</em>.</li>
  <li><strong>Stage 2 — Community Ground-Truth Queue:</strong> AI-approved projects enter a public verification vote. Members commit 5 NCTR skin-in-the-game (strictly 1 vote per member) and attach <em>Offline Field Evidence Notes</em>.</li>
  <li><strong>Graduation &amp; Whistleblower Bounty:</strong> Reaching <strong>3+ votes at &ge;70% approval</strong> graduates the project into a Live Yield Vault. If community whistleblowers expose hidden offline violations and reject the project, the flagger earns a <strong>+15 NCTR Whistleblower Bounty</strong>.</li>
</ul>

<h2>6. Legal Compliance &amp; Important Disclaimers (UK &amp; EU)</h2>
<div class="warn">
  <strong>Utility-Access Framing (Not a Security or Guaranteed Investment):</strong> $NCTR is designed strictly as a digital utility access key and ecological reward unit for ethical auditing, community governance, and verifiable environmental impact certificates. Estimated APYs shown in the portal are illustrative simulations based on real-world renewable energy and biodiversity credit benchmarks and are <strong>not guaranteed financial returns</strong>. NECTAR Protocol does not offer regulated equity shares, securities, or financial advice. Users should only participate with funds they understand and are comfortable using. Operations revenue is accounted for transparently as standard business income under applicable local tax law (e.g., HMRC in the UK).
</div>

<div class="footer-note">
  NECTAR Protocol ($NCTR) • Open Community Edition • Built for 100% Vegan, Pollinator-Safe, Planet-Positive Impact.
</div>

</body>
</html>
"""

def build_pdf():
    os.makedirs(os.path.dirname(OUT_PDF), exist_ok=True)
    story = pymupdf.Story(html=HTML_DOC)
    writer = pymupdf.DocumentWriter(OUT_PDF)
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)

    more = 1
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()

    writer.close()
    print(f"Generated Litepaper PDF: {OUT_PDF}")

if __name__ == "__main__":
    build_pdf()
