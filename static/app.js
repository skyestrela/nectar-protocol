let appData = null;
let swapMode = "buy";
let authMode = "register";
let vaultFilter = "ALL";

function setVaultFilter(filter) {
  vaultFilter = filter;
  ["ALL", "AUTONOMOUS", "PARTNER"].forEach((f) => {
    const btn = document.getElementById(`filter-${f}`);
    if (!btn) return;
    if (f === filter) {
      btn.className = "px-2.5 py-1 rounded-lg font-semibold bg-emerald-500/20 text-emerald-300 cursor-pointer";
    } else {
      btn.className = "px-2.5 py-1 rounded-lg font-semibold text-stone-400 hover:text-white cursor-pointer";
    }
  });
  renderVaults();
}

function initGlobalTooltips() {
  const tip = document.getElementById("globalTooltip");
  if (!tip) return;

  function showFor(btn) {
    const box = btn.parentElement?.querySelector(".info-tip-box");
    if (!box) return;
    tip.innerHTML = box.innerHTML;
    tip.classList.add("visible");

    const rect = btn.getBoundingClientRect();
    const tipRect = tip.getBoundingClientRect();
    const margin = 12;

    // Always prefer opening downward so sticky navbar never covers it
    let top = rect.bottom + 10;
    if (top + tipRect.height > window.innerHeight - margin) {
      top = Math.max(76, rect.top - tipRect.height - 10);
    }

    let left = rect.left + rect.width / 2 - tipRect.width / 2;
    left = Math.max(margin, Math.min(left, window.innerWidth - tipRect.width - margin));

    tip.style.top = `${top}px`;
    tip.style.left = `${left}px`;
  }

  function hide() {
    tip.classList.remove("visible");
  }

  document.addEventListener("mouseover", (e) => {
    const btn = e.target.closest(".info-tip-btn");
    if (btn) showFor(btn);
  });
  document.addEventListener("mouseout", (e) => {
    const btn = e.target.closest(".info-tip-btn");
    if (btn) hide();
  });
  document.addEventListener("focusin", (e) => {
    const btn = e.target.closest(".info-tip-btn");
    if (btn) showFor(btn);
  });
  document.addEventListener("focusout", (e) => {
    const btn = e.target.closest(".info-tip-btn");
    if (btn) hide();
  });
  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".info-tip-btn");
    if (btn) {
      e.stopPropagation();
      showFor(btn);
    } else {
      hide();
    }
  });
  window.addEventListener("scroll", hide, { passive: true });
}

function showToast(message, type = "success") {
  const el = document.getElementById("toast");
  el.textContent = message;
  el.className = "fixed bottom-5 right-5 z-50 max-w-md rounded-xl border px-4 py-3 text-sm font-medium shadow-2xl transition";
  if (type === "error") {
    el.classList.add("bg-rose-950/95", "border-rose-500/50", "text-rose-200");
  } else if (type === "info") {
    el.classList.add("bg-amber-950/95", "border-amber-500/50", "text-amber-200");
  } else {
    el.classList.add("bg-emerald-950/95", "border-emerald-500/50", "text-emerald-200");
  }
  el.classList.remove("hidden");
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => el.classList.add("hidden"), 4500);
}

function switchTab(tab) {
  ["studio", "portfolio", "certificates", "governance", "ledger"].forEach((t) => {
    document.getElementById(`panel-${t}`).classList.toggle("hidden", t !== tab);
    document.getElementById(`tab-${t}`).classList.toggle("active", t === tab);
  });
  if (tab === "portfolio") updateRoiCalculator();
}

function syncFromPayload(data) {
  appData = {
    user: data.user || null,
    state: data.state,
    algorand: data.algorand || (appData ? appData.algorand : null),
    vaults: data.vaults,
    positions: data.positions || [],
    audits: data.audits,
    certificates: data.certificates,
    proposals: data.proposals,
    verification_queue: data.verification_queue || [],
    transactions: data.transactions,
  };
  renderAll();
}

async function fetchState() {
  const res = await fetch("/api/state");
  const data = await res.json();
  syncFromPayload(data);
}

function renderAll() {
  if (!appData) return;
  const s = appData.state;
  const user = appData.user;
  const price = Number(s.nctr_price_gbp || 0.1);
  const activePositions = (appData.positions || []).filter((p) => p.status === "ACTIVE");

  const guestCtrl = document.getElementById("guestAuthControls");
  const memberCtrl = document.getElementById("memberAuthControls");
  if (guestCtrl && memberCtrl) {
    guestCtrl.classList.toggle("hidden", !!user);
    memberCtrl.classList.toggle("hidden", !user);
  }
  const memberBadge = document.getElementById("memberCountBadge");
  if (memberBadge) memberBadge.textContent = `${s.member_count ?? 0}`;

  if (appData.algorand) {
    const a = appData.algorand;
    const badge = document.getElementById("algorandBadge");
    const badgeText = document.getElementById("algorandBadgeText");
    if (badge && badgeText) {
      badge.href = a.explorer_url;
      const netLabel = a.network === "mainnet" ? "MainNet" : "TestNet";
      const chainBal = a.is_algorand && a.onchain_nctr !== null
        ? ` • On-Chain: ${Number(a.onchain_nctr).toLocaleString()} NCTR`
        : "";
      badgeText.textContent = `Algorand ASA #${a.asset_id} (${netLabel})${chainBal}`;
    }
  }

  document.getElementById("tokenBalance").textContent = `${Number(s.wallet_balance).toLocaleString()} NCTR`;
  const addr = user ? user.wallet_address : "Guest";
  document.getElementById("walletAddr").textContent = addr.length > 16
    ? `${addr.slice(0, 6)}...${addr.slice(-4)}`
    : addr;

  document.getElementById("metricPrice").textContent = `£${price.toFixed(4)}`;
  document.getElementById("metricBurned").textContent = `${Number(s.total_burned).toLocaleString()} NCTR`;
  document.getElementById("metricTreasury").textContent = `${Number(s.treasury_balance).toLocaleString()} NCTR`;
  document.getElementById("govTreasuryPool").textContent = `${Number(s.treasury_balance).toLocaleString()} NCTR`;

  const opsBal = Number(s.ops_treasury_balance || 0);
  const opsBalEl = document.getElementById("opsBalanceNctr");
  if (opsBalEl) {
    opsBalEl.textContent = `${opsBal.toLocaleString()} NCTR`;
    document.getElementById("opsBalanceGbp").textContent = `≈ £${(opsBal * price).toFixed(2)}`;
    document.getElementById("opsWithdrawnGbp").textContent = `£${Number(s.ops_withdrawn_gbp || 0).toFixed(2)}`;
    document.getElementById("opsWithdrawnNctr").textContent = `${Number(s.ops_withdrawn_nctr || 0).toLocaleString()} NCTR`;
  }

  const claimable = Number(s.claimable_yield_nctr || 0);
  const staked = Number(s.total_staked_nctr || 0);
  document.getElementById("metricClaimable").textContent = `+${claimable.toFixed(2)} NCTR`;
  document.getElementById("metricClaimableGbp").innerHTML = `≈ £${(claimable * price).toFixed(2)} • <span>${staked.toLocaleString()} NCTR staked</span>`;

  document.getElementById("tabPosCount").textContent = `${activePositions.length}`;
  document.getElementById("tabCertCount").textContent = `${appData.certificates.length}`;
  const pendingVerifications = (appData.verification_queue || []).filter((q) => q.status === "PENDING");
  const pendingEl = document.getElementById("tabPendingCount");
  if (pendingEl) pendingEl.textContent = `${pendingVerifications.length}`;

  // Portfolio summary cards
  document.getElementById("portStaked").textContent = `${staked.toLocaleString()} NCTR`;
  document.getElementById("portStakedGbp").textContent = `≈ £${(staked * price).toFixed(2)}`;
  document.getElementById("portClaimable").textContent = `+${claimable.toFixed(2)} NCTR`;
  document.getElementById("portClaimableGbp").textContent = `≈ £${(claimable * price).toFixed(2)} ready to claim`;
  document.getElementById("portAnnual").textContent = `+${Number(s.projected_annual_yield_nctr || 0).toFixed(2)} NCTR`;
  document.getElementById("portAnnualSub").textContent = `≈ £${(Number(s.projected_annual_yield_nctr || 0) * price).toFixed(2)}/yr (${Number(s.weighted_apy || 0).toFixed(1)}% Avg APY)`;
  document.getElementById("portClaimedTotal").textContent = `${Number(s.total_profit_claimed || 0).toFixed(2)} NCTR`;
  document.getElementById("portCashedOutGbp").textContent = `Cashed out: £${Number(s.total_cashed_out_gbp || 0).toFixed(2)} GBP`;

  const dot = document.getElementById("aiDot");
  const text = document.getElementById("aiEngineText");
  if (s.gemini_configured) {
    dot.className = "w-2 h-2 rounded-full bg-emerald-400 animate-pulse";
    text.textContent = "Gemini 2.5 Flash (Live)";
  } else {
    dot.className = "w-2 h-2 rounded-full bg-amber-400";
    text.textContent = "Charter Engine (Demo)";
  }

  renderVaults();
  renderPositions();
  renderCertificates();
  renderVerificationQueue();
  renderRejectedRegistry();
  renderProposals();
  renderLedger();
  updateSwapEstimate();
  updateRoiCalculator();
}

function renderVaults() {
  const container = document.getElementById("vaultsList");
  const price = Number(appData.state.nctr_price_gbp || 0.1);
  // Put Day-1 Autonomous pools first so users see zero-dependency options right away
  const sorted = [...appData.vaults].sort((a, b) => {
    const aAuto = a.pool_type === "AUTONOMOUS" ? 0 : 1;
    const bAuto = b.pool_type === "AUTONOMOUS" ? 0 : 1;
    return aAuto - bAuto || a.id - b.id;
  });
  const filtered = sorted.filter((v) => {
    if (vaultFilter === "ALL") return true;
    return (v.pool_type || "PARTNER") === vaultFilter;
  });

  container.innerHTML = filtered
    .map((v) => {
      const pct = Math.min(100, Math.round((v.funded_nctr / Math.max(1, v.target_nctr)) * 100));
      const estAnnualNctr = (v.cost_nctr * 0.95 * (v.est_apy / 100)).toFixed(1);
      const estAnnualGbp = (estAnnualNctr * price).toFixed(2);
      const isAuto = v.pool_type === "AUTONOMOUS";
      return `
      <div class="bg-stone-950/85 border ${isAuto ? "border-amber-500/35 hover:border-amber-400/60" : "border-stone-800 hover:border-emerald-700/60"} rounded-xl p-4 space-y-3 transition">
        <div class="flex flex-wrap justify-between items-start gap-2">
          <div>
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-[11px] font-bold tracking-wider uppercase ${isAuto ? "text-amber-300" : "text-emerald-400"}">${escapeHtml(v.category)}</span>
              ${isAuto ? `<span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-400/15 text-amber-300 border border-amber-400/35">⚡ Day-1 Ready • No Company Needed</span>` : `<span class="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-stone-800 text-stone-300">🌱 Verified Partner</span>`}
              <span class="text-[11px] text-stone-500">• ${escapeHtml(v.location)}</span>
            </div>
            <h4 class="font-bold text-white text-base mt-1">${escapeHtml(v.name)}</h4>
          </div>
          <div class="flex items-center gap-2">
            <span class="bg-emerald-500/15 text-emerald-300 border border-emerald-500/40 text-xs px-2.5 py-1 rounded-lg font-mono font-bold flex items-center gap-1.5">
              ${Number(v.est_apy).toFixed(1)}% Est. APY
              <span class="info-tip">
                <button type="button" class="info-tip-btn" aria-label="Yield Source">i</button>
                <span class="info-tip-box">
                  <strong class="text-emerald-300 block mb-1">Where Your Profit Comes From</strong>
                  ${escapeHtml(v.yield_source || "Verified green credit sales & protocol revenue share")}
                </span>
              </span>
            </span>
            <span class="bg-stone-900 text-amber-300 border border-amber-500/30 text-xs px-2.5 py-1 rounded-lg font-mono font-bold">
              ${Number(v.cost_nctr).toLocaleString()} NCTR
            </span>
          </div>
        </div>

        <p class="text-xs text-stone-400 leading-relaxed">${escapeHtml(v.description)}</p>

        <div class="bg-emerald-950/35 border border-emerald-900/50 rounded-lg px-3 py-2 flex flex-wrap items-center justify-between gap-2 text-xs">
          <span class="text-emerald-200">
            💰 Est. Return: <strong class="font-mono text-emerald-300">+${estAnnualNctr} NCTR/yr (≈ £${estAnnualGbp})</strong> + principal stays yours
          </span>
          <span class="text-[11px] text-stone-400">Yield source: ${escapeHtml((v.yield_source || "").split("+")[0])}</span>
        </div>

        <div class="flex flex-wrap gap-2 text-[11px] font-mono">
          <span class="bg-stone-900 border border-stone-800 px-2 py-0.5 rounded text-emerald-300">Vegan ${v.vegan_score}/100</span>
          <span class="bg-stone-900 border border-stone-800 px-2 py-0.5 rounded text-amber-300">Bee-Safe ${v.pollinator_score}/100</span>
          <span class="bg-stone-900 border border-stone-800 px-2 py-0.5 rounded text-sky-300">Planet ${v.planet_score}/100</span>
        </div>

        <div class="space-y-1">
          <div class="flex justify-between text-[11px] text-stone-400">
            <span>Vault Funded: <strong class="text-stone-200">${Number(v.funded_nctr).toLocaleString()} / ${Number(v.target_nctr).toLocaleString()} NCTR</strong></span>
            <span class="font-mono text-emerald-400">${pct}%</span>
          </div>
          <div class="w-full h-1.5 bg-stone-800 rounded-full overflow-hidden">
            <div class="h-full bg-gradient-to-r from-emerald-500 to-amber-400" style="width:${pct}%"></div>
          </div>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-2 pt-1">
          <span class="text-[11px] text-stone-400">Impact: ${escapeHtml(v.impact_metric)}</span>
          <button onclick="fundVault(${v.id})" class="bg-emerald-500/15 hover:bg-emerald-500 hover:text-stone-950 border border-emerald-500/40 text-emerald-300 font-semibold px-4 py-2 rounded-lg text-xs transition cursor-pointer">
            Stake ${Number(v.cost_nctr).toLocaleString()} NCTR &amp; Earn ${Number(v.est_apy).toFixed(1)}% APY
          </button>
        </div>
      </div>
    `;
    })
    .join("");
}

function renderPositions() {
  const list = document.getElementById("positionsList");
  const price = Number(appData.state.nctr_price_gbp || 0.1);
  const positions = appData.positions || [];

  if (!positions.length) {
    list.innerHTML = `
      <div class="bg-stone-950/70 border border-stone-800 rounded-xl p-8 text-center space-y-2">
        <div class="text-2xl">🌱</div>
        <div class="font-bold text-white text-sm">No Active Yield Positions Yet</div>
        <p class="text-xs text-stone-400">Stake $NCTR in any Verified Green Yield Vault to start accruing real-world returns.</p>
        <button onclick="switchTab('studio')" class="mt-2 bg-emerald-500 hover:bg-emerald-400 text-stone-950 font-bold text-xs px-4 py-2 rounded-lg cursor-pointer">Browse Yield Vaults</button>
      </div>
    `;
    return;
  }

  list.innerHTML = positions
    .map((p) => {
      const isActive = p.status === "ACTIVE";
      const stakedGbp = (p.staked_nctr * price).toFixed(2);
      const yieldGbp = (p.accrued_yield_nctr * price).toFixed(2);
      return `
      <div class="bg-stone-950/85 border ${isActive ? "border-emerald-800/50" : "border-stone-800 opacity-65"} rounded-xl p-4 flex flex-wrap items-center justify-between gap-4 text-xs">
        <div class="space-y-1">
          <div class="flex items-center gap-2">
            <span class="px-2 py-0.5 rounded font-mono text-[10px] font-bold ${isActive ? "bg-emerald-500/15 text-emerald-300" : "bg-stone-800 text-stone-400"}">${p.status}</span>
            <span class="font-bold text-white text-sm">${escapeHtml(p.vault_name)}</span>
            <span class="font-mono text-amber-400">${Number(p.est_apy).toFixed(1)}% APY</span>
          </div>
          <div class="text-stone-400 font-mono">
            Principal: <strong class="text-stone-200">${Number(p.staked_nctr).toFixed(2)} NCTR (£${stakedGbp})</strong>
            • Elapsed: ${p.days_elapsed} days • Cert: ${escapeHtml(p.cert_code)}
          </div>
        </div>

        <div class="flex items-center gap-4">
          <div class="text-right">
            <div class="text-[11px] text-stone-400">Accrued Profit</div>
            <div class="font-mono font-bold text-emerald-400 text-sm">+${Number(p.accrued_yield_nctr).toFixed(2)} NCTR</div>
            <div class="text-[11px] text-stone-500 font-mono">≈ £${yieldGbp}</div>
          </div>
          ${
            isActive
              ? `<button onclick="unstakePosition(${p.id})" class="bg-stone-800 hover:bg-amber-400 hover:text-stone-950 border border-stone-700 text-stone-200 font-semibold px-3.5 py-2 rounded-lg transition cursor-pointer">Unstake</button>`
              : `<span class="text-stone-500 italic">Closed</span>`
          }
        </div>
      </div>
    `;
    })
    .join("");
}

function updateRoiCalculator() {
  const stakeNctr = parseFloat(document.getElementById("calcStakeRange")?.value || "1000");
  const apy = parseFloat(document.getElementById("calcVaultSelect")?.value || "11.4");
  const mult = parseFloat(document.getElementById("calcMultRange")?.value || "1.5");
  const currentPrice = appData ? Number(appData.state.nctr_price_gbp) : 0.1;
  const futurePrice = currentPrice * mult;

  const startCostGbp = stakeNctr * currentPrice;
  const effectivePrincipal = stakeNctr * 0.95; // after 5% protocol fee
  const annualYieldNctr = effectivePrincipal * (apy / 100);
  const totalEndNctr = effectivePrincipal + annualYieldNctr;
  const projectedValueGbp = totalEndNctr * futurePrice;
  const netProfitGbp = projectedValueGbp - startCostGbp;
  const netPct = startCostGbp > 0 ? (netProfitGbp / startCostGbp) * 100 : 0;

  document.getElementById("calcStakeLabel").textContent = `${stakeNctr.toLocaleString()} NCTR (£${startCostGbp.toFixed(0)})`;
  document.getElementById("calcApyLabel").textContent = `${apy.toFixed(1)}% APY`;
  document.getElementById("calcMultLabel").textContent = `${mult.toFixed(2)}x (£${futurePrice.toFixed(3)}/NCTR)`;

  document.getElementById("calcYieldOut").textContent = `+${annualYieldNctr.toFixed(1)} NCTR`;
  document.getElementById("calcYieldGbp").textContent = `≈ £${(annualYieldNctr * futurePrice).toFixed(2)} at projected rate`;
  document.getElementById("calcTotalValue").textContent = `£${projectedValueGbp.toFixed(2)}`;
  document.getElementById("calcStartCost").textContent = `Starting stake: £${startCostGbp.toFixed(2)}`;
  document.getElementById("calcNetProfit").textContent = `${netProfitGbp >= 0 ? "+" : ""}£${netProfitGbp.toFixed(2)} (${netPct >= 0 ? "+" : ""}${netPct.toFixed(1)}%)`;
}

async function simulateYield(days = 30) {
  const res = await fetch("/api/positions/simulate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ days }),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Could not simulate yield", "error");
  syncFromPayload(data);
  showToast(`Simulated +${days} days! Earned +${data.simulation.yield_added_nctr} NCTR yield & rate moved to £${data.simulation.new_price_gbp.toFixed(4)}.`);
}

async function claimAllYield() {
  const res = await fetch("/api/positions/claim", { method: "POST" });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "No yield to claim", "info");
  syncFromPayload(data);
  showToast(`Claimed +${data.claim.claimed_nctr} NCTR (≈ £${data.claim.gbp_value.toFixed(2)}) into your wallet!`);
}

async function unstakePosition(positionId) {
  const res = await fetch(`/api/positions/${positionId}/unstake`, { method: "POST" });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Could not unstake", "error");
  syncFromPayload(data);
  showToast(`Unstaked +${data.unstake.returned_nctr} NCTR (${data.unstake.principal} principal + ${data.unstake.yield} yield) back to your wallet!`);
}

function renderCertificates() {
  const gallery = document.getElementById("certGallery");
  if (!appData.certificates.length) {
    gallery.innerHTML = `
      <div class="md:col-span-2 glass-card rounded-2xl p-10 text-center space-y-2">
        <div class="text-3xl">🌿</div>
        <h4 class="font-bold text-white">No Impact Certificates Minted Yet</h4>
        <p class="text-sm text-stone-400">Stake $NCTR in any Verified Green Yield Vault to mint your first downloadable certificate.</p>
      </div>
    `;
    return;
  }

  gallery.innerHTML = appData.certificates
    .map(
      (c) => `
      <div class="glass-card rounded-2xl overflow-hidden flex flex-col">
        <div class="bg-stone-950 p-3 border-b border-stone-800 cursor-pointer" onclick="openCertModal('${escapeHtml(c.file_url)}', '${escapeHtml(c.cert_code)} — ${escapeHtml(c.vault_name)}')">
          <img src="${escapeHtml(c.file_url)}" alt="${escapeHtml(c.cert_code)}" class="w-full rounded-lg hover:opacity-95 transition" />
        </div>
        <div class="p-4 flex items-center justify-between gap-3 text-xs">
          <div>
            <div class="font-mono font-bold text-amber-400">${escapeHtml(c.cert_code)}</div>
            <div class="text-stone-300 font-semibold">${escapeHtml(c.vault_name)}</div>
            <div class="text-stone-500 font-mono mt-0.5">${escapeHtml(c.tx_hash)} • ${escapeHtml(c.created_at)}</div>
          </div>
          <div class="flex gap-2">
            <button onclick="openCertModal('${escapeHtml(c.file_url)}', '${escapeHtml(c.cert_code)} — ${escapeHtml(c.vault_name)}')" class="bg-stone-800 hover:bg-stone-700 text-stone-200 px-3 py-1.5 rounded-lg cursor-pointer">Inspect</button>
            <a href="${escapeHtml(c.file_url)}" download class="bg-emerald-500/20 hover:bg-emerald-500 hover:text-stone-950 text-emerald-300 border border-emerald-500/40 px-3 py-1.5 rounded-lg font-semibold transition">SVG</a>
          </div>
        </div>
      </div>
    `
    )
    .join("");
}

function renderProposals() {
  const list = document.getElementById("proposalsList");
  list.innerHTML = appData.proposals
    .map((p) => {
      const totalVotes = p.votes_for + p.votes_against;
      const forPct = totalVotes ? Math.round((p.votes_for / totalVotes) * 100) : 0;
      return `
      <div class="glass-card rounded-2xl p-5 flex flex-col justify-between space-y-4">
        <div class="space-y-2">
          <div class="flex items-center justify-between">
            <span class="text-[11px] font-mono uppercase px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300">${escapeHtml(p.status)}</span>
            <span class="text-xs font-mono text-amber-400 font-bold">${Number(p.requested_nctr).toLocaleString()} NCTR</span>
          </div>
          <h4 class="font-bold text-white text-base">${escapeHtml(p.title)}</h4>
          <p class="text-[11px] text-emerald-300/80">Recipient: ${escapeHtml(p.recipient)}</p>
          <p class="text-xs text-stone-400 leading-relaxed">${escapeHtml(p.description)}</p>
        </div>

        <div class="space-y-3">
          <div class="space-y-1">
            <div class="flex justify-between text-xs">
              <span class="text-emerald-300">For: ${p.votes_for}</span>
              <span class="text-rose-300">Against: ${p.votes_against}</span>
            </div>
            <div class="w-full h-1.5 bg-rose-950 rounded-full overflow-hidden">
              <div class="h-full bg-emerald-400" style="width:${forPct}%"></div>
            </div>
          </div>

          <div class="grid grid-cols-2 gap-2">
            <button onclick="voteProposal(${p.id}, true)" class="bg-emerald-500/15 hover:bg-emerald-500 hover:text-stone-950 border border-emerald-500/40 text-emerald-300 font-semibold py-2 rounded-lg text-xs transition cursor-pointer">
              Vote FOR (10 NCTR)
            </button>
            <button onclick="voteProposal(${p.id}, false)" class="bg-stone-800 hover:bg-rose-500/20 border border-stone-700 hover:border-rose-500/40 text-stone-300 hover:text-rose-300 font-semibold py-2 rounded-lg text-xs transition cursor-pointer">
              Vote AGAINST
            </button>
          </div>
        </div>
      </div>
    `;
    })
    .join("");
}

function renderLedger() {
  const ledger = document.getElementById("ledgerList");
  if (!appData.transactions.length) {
    ledger.innerHTML = `<p class="text-xs text-stone-500 italic">No on-chain activity yet. Acquire $NCTR to start.</p>`;
  } else {
    ledger.innerHTML = appData.transactions
      .map(
        (tx) => `
      <div class="bg-stone-950/80 border border-stone-800 rounded-xl p-3 flex items-center justify-between gap-3 text-xs">
        <div>
          <div class="font-semibold text-stone-200">${escapeHtml(tx.title)}</div>
          <div class="font-mono text-[11px] text-stone-500 mt-0.5">${escapeHtml(tx.tx_hash)} • ${escapeHtml(tx.created_at)}</div>
          ${tx.burned_nctr > 0 ? `<div class="text-[11px] text-rose-400 mt-0.5">🔥 Burned ${tx.burned_nctr} NCTR • 🐝 Treasury +${tx.treasury_nctr} NCTR</div>` : ""}
        </div>
        <div class="font-mono font-bold ${tx.amount_nctr >= 0 ? "text-emerald-400" : "text-amber-400"}">
          ${tx.amount_nctr >= 0 ? "+" : ""}${tx.amount_nctr} NCTR
        </div>
      </div>
    `
      )
      .join("");
  }

  const auditsEl = document.getElementById("auditHistoryList");
  if (!appData.audits.length) {
    auditsEl.innerHTML = `<p class="text-xs text-stone-500 italic">No AI ethical audits recorded yet.</p>`;
  } else {
    auditsEl.innerHTML = appData.audits
      .map((a) => {
        const pass = a.verdict === "APPROVED";
        return `
        <div class="bg-stone-950/80 border border-stone-800 rounded-xl p-3.5 space-y-2 text-xs">
          <div class="flex items-center justify-between gap-2">
            <span class="font-bold text-white">${escapeHtml(a.project_name)}</span>
            <span class="px-2 py-0.5 rounded-full font-bold border ${pass ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/40" : "bg-rose-500/15 text-rose-300 border-rose-500/40"}">${a.verdict}</span>
          </div>
          <p class="text-stone-400">${escapeHtml(a.summary)}</p>
          <div class="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-stone-500">
            <span>V:${a.vegan_score} • B:${a.pollinator_score} • P:${a.planet_impact_score}</span>
            <span>${escapeHtml(a.engine)}</span>
          </div>
        </div>
      `;
      })
      .join("");
  }
}

function fillSample(type) {
  const box = document.getElementById("auditInput");
  if (type === "pass") {
    box.value = "VerdePulse Oats is a stock-free organic oat and fava-bean farm powered by 100% solar irrigation, regenerative no-till soil practices, zero animal inputs, and dedicated pesticide-free clover wildflower corridors for native solitary bees.";
  } else if (type === "solar") {
    box.value = "SunBloom Agrivoltaics builds community-owned elevated solar panels above organic vegan berry fields in Devon, planting native wildflower meadows underneath with zero herbicides, zero neonicotinoids, and zero livestock grazing.";
  } else {
    box.value = "GreenValley Dairy Co. installed solar panels on its barns and reduced plastic packaging by 15%, while operating intensive cattle farming for milk and spraying neonicotinoids on its feed corn crops.";
  }
}

async function runAudit() {
  const description = document.getElementById("auditInput").value.trim();
  if (!description) return showToast("Enter a company or project description first.", "error");

  const btn = document.getElementById("auditBtn");
  btn.disabled = true;
  btn.textContent = "Auditing Against Vegan & Bee-Safe Charter...";

  try {
    const res = await fetch("/api/audit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ description }),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.error || "Audit failed", "error");
      if (res.status === 401) openAuthModal("register");
      else if (res.status === 402) openSwapModal("buy");
      return;
    }

    syncFromPayload(data);
    const a = data.audit;
    const pass = a.verdict === "APPROVED";
    const resultBox = document.getElementById("auditResult");
    resultBox.classList.remove("hidden");
    resultBox.innerHTML = `
      <div class="flex items-center justify-between gap-2">
        <div>
          <div class="font-bold text-white">${escapeHtml(a.project_name)}</div>
          <div class="text-[11px] text-stone-500 font-mono">${escapeHtml(a.engine)}</div>
        </div>
        <span class="px-2.5 py-0.5 rounded-full text-xs font-bold border ${pass ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40" : "bg-rose-500/20 text-rose-300 border-rose-500/40"}">${a.verdict}</span>
      </div>
      <div class="grid grid-cols-3 gap-2 text-center bg-stone-900 p-2.5 rounded-lg">
        <div><div class="text-[11px] text-stone-400">Vegan</div><div class="font-mono font-bold text-emerald-300">${a.vegan_score}/100</div></div>
        <div><div class="text-[11px] text-stone-400">Bee-Safe</div><div class="font-mono font-bold text-amber-300">${a.pollinator_score}/100</div></div>
        <div><div class="text-[11px] text-stone-400">Planet</div><div class="font-mono font-bold text-sky-300">${a.planet_impact_score}/100</div></div>
      </div>
      <p class="text-stone-300 text-xs leading-relaxed">${escapeHtml(a.summary)}</p>
      ${a.red_flags && a.red_flags.length ? `<div class="text-rose-400 text-xs bg-rose-950/50 border border-rose-900/60 rounded-lg p-2.5"><strong>Red Flags:</strong> ${a.red_flags.map(escapeHtml).join(" • ")}</div>` : ""}
      ${pass ? `<button onclick="submitToVerification(${a.id})" class="w-full bg-amber-400 hover:bg-amber-300 text-stone-950 font-bold py-2.5 rounded-lg text-xs transition cursor-pointer">Stage 2: Submit to Community Verification Queue →</button>` : ""}
    `;
    showToast(`Stage 1 AI Audit complete (${a.verdict}) — 12.5 NCTR burned, 12.5 NCTR to Pollinator Treasury.`);
  } catch (err) {
    showToast("Network error running audit: " + err.message, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Run AI Ethical Audit (25 NCTR)";
  }
}

async function submitToVerification(auditId) {
  const res = await fetch("/api/verification/submit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      audit_id: auditId,
      category: "COMMUNITY VERIFIED",
      location: "AI Pre-Screened Eco Project",
      cost_nctr: 100,
      est_apy: 9.2,
      impact_metric: "Verified 100% vegan & pollinator-safe impact unit",
    }),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Could not submit to verification queue", "error");
  syncFromPayload(data);
  switchTab("governance");
  showToast(`"${data.candidate.project_name}" entered Stage 2 Community Verification! Vote with field evidence to graduate it into a Live Yield Vault.`);
}

function renderVerificationQueue() {
  const list = document.getElementById("verificationQueueList");
  if (!list) return;
  const items = appData.verification_queue || [];
  if (!items.length) {
    list.innerHTML = `<div class="md:col-span-2 glass-card rounded-2xl p-8 text-center text-xs text-stone-400">No companies in the Community Verification Queue yet. Run an AI Ethical Audit to submit one.</div>`;
    return;
  }

  list.innerHTML = items
    .map((q) => {
      const total = q.votes_for + q.votes_against;
      const pct = total ? Math.round((q.votes_for / total) * 100) : 0;
      const isPending = q.status === "PENDING";
      const badgeClass =
        q.status === "VERIFIED"
          ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
          : q.status === "REJECTED"
          ? "bg-rose-500/20 text-rose-300 border-rose-500/40"
          : "bg-amber-400/15 text-amber-300 border-amber-400/40";
      const statusLabel =
        q.status === "VERIFIED"
          ? "✓ GRADUATED TO LIVE VAULT"
          : q.status === "REJECTED"
          ? "✕ REJECTED BY COMMUNITY"
          : `PENDING VOTE (${q.votes_for}/${q.quorum_required} FOR)`;

      const notesHtml = (q.notes || []).length
        ? q.notes
            .map(
              (n) => `
          <div class="bg-stone-950 border ${n.support ? "border-emerald-900/60" : "border-rose-900/60"} rounded-lg p-2.5 text-[11px] space-y-1">
            <div class="flex justify-between items-center">
              <span class="font-bold ${n.support ? "text-emerald-300" : "text-rose-300"}">${n.support ? "✅ Verified Field Note" : "🚩 Offline Red-Flag Note"}</span>
              <span class="font-mono text-stone-500">${escapeHtml(n.voter_wallet)}</span>
            </div>
            <p class="text-stone-300">${escapeHtml(n.field_note)}</p>
          </div>`
            )
            .join("")
        : `<p class="text-[11px] text-stone-500 italic">No offline field notes submitted yet.</p>`;

      return `
      <div class="glass-card rounded-2xl p-5 flex flex-col justify-between space-y-4">
        <div class="space-y-2.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-[10px] font-mono uppercase px-2.5 py-0.5 rounded-full border font-bold ${badgeClass}">${statusLabel}</span>
            <span class="text-xs font-mono text-emerald-300 font-bold">${Number(q.est_apy).toFixed(1)}% Est. APY</span>
          </div>
          <div>
            <h4 class="font-bold text-white text-base">${escapeHtml(q.project_name)}</h4>
            <div class="text-[11px] text-stone-400">${escapeHtml(q.category)} • ${escapeHtml(q.location)}</div>
          </div>
          <p class="text-xs text-stone-300 leading-relaxed">${escapeHtml(q.description)}</p>
          <div class="flex flex-wrap gap-2 text-[11px] font-mono">
            <span class="bg-stone-900 border border-stone-800 px-2 py-0.5 rounded text-emerald-300">AI Vegan ${q.vegan_score}/100</span>
            <span class="bg-stone-900 border border-stone-800 px-2 py-0.5 rounded text-amber-300">AI Bee-Safe ${q.pollinator_score}/100</span>
            <span class="bg-stone-900 border border-stone-800 px-2 py-0.5 rounded text-sky-300">AI Planet ${q.planet_score}/100</span>
          </div>

          <div class="space-y-1 pt-1">
            <div class="flex justify-between text-xs">
              <span class="text-emerald-300">Verify (FOR): ${q.votes_for}</span>
              <span class="text-stone-400 font-mono">${pct}% Approval</span>
              <span class="text-rose-300">Flag (AGAINST): ${q.votes_against}</span>
            </div>
            <div class="w-full h-1.5 bg-rose-950 rounded-full overflow-hidden">
              <div class="h-full bg-emerald-400" style="width:${pct}%"></div>
            </div>
          </div>

          <div class="space-y-1.5 pt-1">
            <div class="text-[10px] uppercase tracking-wider text-stone-400 font-bold">Community Field Evidence Notes</div>
            ${notesHtml}
          </div>
        </div>

        ${
          isPending
            ? (appData.state.voted_verifications || []).includes(q.id)
              ? `<div class="text-xs text-emerald-300 bg-emerald-950/40 border border-emerald-800/60 rounded-lg py-2 text-center font-semibold">✓ You already cast your member vote on this project</div>`
              : `<div class="space-y-2.5 pt-2 border-t border-stone-800">
                <input id="fieldNote-${q.id}" type="text" placeholder="Add offline field evidence or local knowledge (optional)..." class="w-full bg-stone-950 border border-stone-700 rounded-lg px-3 py-2 text-xs text-white placeholder-stone-500 focus:outline-none focus:border-emerald-500" />
                <div class="grid grid-cols-2 gap-2">
                  <button onclick="voteVerification(${q.id}, true)" class="bg-emerald-500/15 hover:bg-emerald-500 hover:text-stone-950 border border-emerald-500/40 text-emerald-300 font-bold py-2 rounded-lg text-xs transition cursor-pointer">
                    ✅ Verify &amp; Trust (5 NCTR)
                  </button>
                  <button onclick="voteVerification(${q.id}, false)" class="bg-rose-950/60 hover:bg-rose-500 hover:text-white border border-rose-500/40 text-rose-300 font-bold py-2 rounded-lg text-xs transition cursor-pointer">
                    🚩 Flag Issue (5 NCTR)
                  </button>
                </div>
              </div>`
            : q.status === "VERIFIED"
            ? `<button onclick="switchTab('studio')" class="w-full bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/40 text-emerald-300 font-bold py-2 rounded-lg text-xs cursor-pointer">View Live in Yield Vaults →</button>`
            : `<div class="text-xs text-rose-400 text-center font-semibold">Blocked from Yield Vaults by Community Vote</div>`
        }
      </div>
    `;
    })
    .join("");
}

async function voteVerification(queueId, support) {
  const noteInput = document.getElementById(`fieldNote-${queueId}`);
  const fieldNote = noteInput ? noteInput.value.trim() : "";
  const res = await fetch(`/api/verification/${queueId}/vote`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ support, field_note: fieldNote }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.error || "Could not record verification vote", "error");
    if (res.status === 401) openAuthModal("register");
    else if (res.status === 402) openSwapModal("buy");
    return;
  }
  syncFromPayload(data);
  const v = data.verification;
  if (v.new_status === "VERIFIED") {
    showToast(`🎉 "${v.candidate.project_name}" passed Community Verification and GRADUATED into Live Yield Vaults!`);
  } else if (v.new_status === "REJECTED") {
    showToast(`🚩 "${v.candidate.project_name}" was rejected by the community! ${v.bounty_paid ? `Earned +${v.bounty_paid} NCTR Whistleblower Bounty!` : ""}`, "info");
  } else {
    showToast(`Verification vote recorded (${support ? "VERIFY" : "FLAG"}) — 2.5 NCTR burned, 2.5 NCTR to Treasury.`);
  }
}

function renderRejectedRegistry() {
  const rejectedAudits = (appData.audits || [])
    .filter((a) => a.verdict === "REJECTED")
    .map((a) => ({
      name: a.project_name,
      stage: "Stage 1: AI Ethical Screener",
      vegan: a.vegan_score,
      bee: a.pollinator_score,
      planet: a.planet_impact_score,
      summary: a.summary,
      flags: a.red_flags || [],
      created_at: a.created_at,
    }));

  const rejectedCommunity = (appData.verification_queue || [])
    .filter((q) => q.status === "REJECTED")
    .map((q) => ({
      name: q.project_name,
      stage: "Stage 2: Community Whistleblower Vote",
      vegan: q.vegan_score,
      bee: q.pollinator_score,
      planet: q.planet_score,
      summary: q.description,
      flags: (q.notes || []).filter((n) => !n.support).map((n) => n.field_note),
      created_at: q.created_at,
    }));

  const allRejected = [...rejectedCommunity, ...rejectedAudits];
  const totalEl = document.getElementById("rejectedTotalCount");
  const miniCountEl = document.getElementById("miniRejectedCount");
  if (totalEl) totalEl.textContent = `${allRejected.length}`;
  if (miniCountEl) miniCountEl.textContent = `${allRejected.length}`;

  const miniList = document.getElementById("miniRejectedList");
  if (miniList) {
    if (!allRejected.length) {
      miniList.innerHTML = `<p class="text-[11px] text-stone-500 italic">No rejected companies logged yet.</p>`;
    } else {
      miniList.innerHTML = allRejected
        .slice(0, 3)
        .map(
          (r) => `
        <div class="bg-rose-950/30 border border-rose-900/50 rounded-lg px-2.5 py-1.5 text-[11px] flex items-center justify-between gap-2">
          <span class="font-semibold text-rose-200 truncate">✕ ${escapeHtml(r.name)}</span>
          <span class="font-mono text-rose-400 shrink-0">V:${r.vegan} B:${r.bee} P:${r.planet}</span>
        </div>`
        )
        .join("");
    }
  }

  const fullList = document.getElementById("rejectedRegistryList");
  if (!fullList) return;
  if (!allRejected.length) {
    fullList.innerHTML = `<div class="md:col-span-2 glass-card rounded-2xl p-6 text-center text-xs text-stone-500">No rejected companies recorded yet.</div>`;
    return;
  }

  fullList.innerHTML = allRejected
    .map(
      (r) => `
    <div class="bg-stone-950/90 border border-rose-900/55 rounded-2xl p-5 space-y-3 text-xs">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h4 class="font-bold text-white text-sm">🚫 ${escapeHtml(r.name)}</h4>
          <div class="text-[11px] text-rose-300/80 font-mono">${escapeHtml(r.stage)} • ${escapeHtml(r.created_at)}</div>
        </div>
        <span class="px-2.5 py-0.5 rounded-full font-bold bg-rose-500/20 text-rose-300 border border-rose-500/40">REJECTED</span>
      </div>
      <div class="grid grid-cols-3 gap-2 text-center bg-stone-900/90 p-2 rounded-lg font-mono">
        <div><div class="text-[10px] text-stone-400">Vegan</div><div class="font-bold text-rose-300">${r.vegan}/100</div></div>
        <div><div class="text-[10px] text-stone-400">Bee-Safe</div><div class="font-bold text-rose-300">${r.bee}/100</div></div>
        <div><div class="text-[10px] text-stone-400">Planet</div><div class="font-bold text-rose-300">${r.planet}/100</div></div>
      </div>
      <p class="text-stone-300 leading-relaxed">${escapeHtml(r.summary)}</p>
      ${
        r.flags && r.flags.length
          ? `<div class="bg-rose-950/45 border border-rose-900/60 rounded-lg p-2.5 space-y-1">
              <div class="text-[10px] uppercase tracking-wider font-bold text-rose-300">Rejection Notes &amp; Red Flags</div>
              <ul class="list-disc list-inside text-rose-200/90 space-y-0.5">
                ${r.flags.map((f) => `<li>${escapeHtml(f)}</li>`).join("")}
              </ul>
            </div>`
          : ""
      }
    </div>
  `
    )
    .join("");
}

async function fundVault(vaultId) {
  const res = await fetch(`/api/vaults/${vaultId}/fund`, { method: "POST" });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.error || "Could not stake in vault", "error");
    if (res.status === 401) openAuthModal("register");
    else if (res.status === 402) openSwapModal("buy");
    return;
  }
  syncFromPayload(data);
  const c = data.certificate;
  showToast(`Staked & Minted Certificate ${c.cert_code}! Now earning real-world yield in My Portfolio.`);
  openCertModal(c.file_url, `${c.cert_code} — ${c.vault_name}`);
}

async function voteProposal(proposalId, support) {
  const res = await fetch(`/api/proposals/${proposalId}/vote`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ support }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.error || "Vote failed", "error");
    if (res.status === 401) openAuthModal("register");
    else if (res.status === 402) openSwapModal("buy");
    return;
  }
  syncFromPayload(data);
  showToast(`Recorded governance vote (${support ? "FOR" : "AGAINST"}) — 5 NCTR burned, 5 NCTR to Treasury.`);
}

// Wallet-Only Auth Modal
function openAuthModal() {
  document.getElementById("authModal").classList.remove("hidden");
  const inp = document.getElementById("walletLoginInput");
  if (inp) inp.focus();
}
function closeAuthModal() {
  document.getElementById("authModal").classList.add("hidden");
}
async function loginWithWalletAddress(walletAddress) {
  const res = await fetch("/api/auth/wallet", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ wallet_address: walletAddress }),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Could not connect wallet", "error");
  syncFromPayload(data);
  closeAuthModal();
  const shortAddr = walletAddress.length > 14 ? `${walletAddress.slice(0, 6)}...${walletAddress.slice(-4)}` : walletAddress;
  showToast(
    data.is_new
      ? `Wallet ${shortAddr} connected! Received +100 NCTR Founding Member Grant.`
      : `Welcome back, ${shortAddr}!`
  );
}
async function submitWalletLogin() {
  const addr = (document.getElementById("walletLoginInput")?.value || "").trim();
  if (!addr) return showToast("Paste a wallet address or click Connect Phantom.", "error");
  await loginWithWalletAddress(addr);
}
async function connectPhantomLogin() {
  if (window.solana && window.solana.isPhantom) {
    try {
      const resp = await window.solana.connect();
      await loginWithWalletAddress(resp.publicKey.toString());
    } catch (e) {
      showToast("Phantom connection cancelled.", "info");
    }
  } else {
    showToast("Phantom extension not detected in this browser — paste any wallet address or click Generate Starter Wallet below!", "info");
  }
}
async function generateInstantWallet() {
  const chars = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
  let rand = "NCTR";
  for (let i = 0; i < 36; i++) rand += chars[Math.floor(Math.random() * chars.length)];
  await loginWithWalletAddress(rand);
}
async function logoutUser() {
  const res = await fetch("/api/auth/logout", { method: "POST" });
  syncFromPayload(await res.json());
  showToast("Wallet disconnected. You can still browse public vaults and registries.", "info");
}

async function withdrawOps() {
  const amount = parseFloat(document.getElementById("opsAmountInput").value || "0");
  const method = document.getElementById("opsMethodSelect").value;
  const pin = document.getElementById("opsPinInput").value.trim();
  const res = await fetch("/api/ops/withdraw", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ amount_nctr: amount, method, destination: "Founder UK Account", admin_pin: pin }),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Operations payout failed", "error");
  syncFromPayload(data);
  document.getElementById("opsPinInput").value = "";
  showToast(`Recorded Operations Payout: ${data.payout.amount_nctr} NCTR (≈ £${data.payout.gbp_value.toFixed(2)}) via ${data.payout.method}.`);
}

// Swap / Cash Out Modal
function openSwapModal(mode = "buy") {
  setSwapMode(mode);
  document.getElementById("swapModal").classList.remove("hidden");
  updateSwapEstimate();
}
function closeSwapModal() {
  document.getElementById("swapModal").classList.add("hidden");
}
function setSwapMode(mode) {
  swapMode = mode;
  const buyBtn = document.getElementById("swapTabBuy");
  const sellBtn = document.getElementById("swapTabSell");
  const desc = document.getElementById("swapModeDesc");
  const estLabel = document.getElementById("swapEstimateLabel");
  const submit = document.getElementById("swapSubmitBtn");

  if (mode === "buy") {
    buyBtn.className = "py-2 rounded-lg text-xs font-bold bg-amber-400 text-stone-950 cursor-pointer";
    sellBtn.className = "py-2 rounded-lg text-xs font-bold text-stone-400 hover:text-white cursor-pointer";
    desc.innerHTML = `Zero-friction checkout: pay in GBP while the protocol automatically market-buys <strong class="text-amber-300">$NCTR</strong> from the bonding curve into your wallet.`;
    estLabel.textContent = "Estimated Fiat Checkout";
    submit.textContent = "Confirm Instant Buy";
    submit.className = "w-full bg-amber-400 hover:bg-amber-300 text-stone-950 font-bold py-3 rounded-xl transition cursor-pointer";
  } else {
    sellBtn.className = "py-2 rounded-lg text-xs font-bold bg-emerald-400 text-stone-950 cursor-pointer";
    buyBtn.className = "py-2 rounded-lg text-xs font-bold text-stone-400 hover:text-white cursor-pointer";
    desc.innerHTML = `Convert your <strong class="text-emerald-300">$NCTR</strong> wallet balance (including claimed vault profits) back into <strong class="text-white">£ GBP</strong> at the live bonding-curve rate.`;
    estLabel.textContent = "You Receive in GBP";
    submit.textContent = "Confirm Cash Out to GBP";
    submit.className = "w-full bg-emerald-500 hover:bg-emerald-400 text-stone-950 font-bold py-3 rounded-xl transition cursor-pointer";
  }
  updateSwapEstimate();
}
function setSwapAmount(n) {
  document.getElementById("swapAmountInput").value = n;
  updateSwapEstimate();
}
function updateSwapEstimate() {
  const amt = parseFloat(document.getElementById("swapAmountInput")?.value || "500") || 0;
  const price = appData ? Number(appData.state.nctr_price_gbp) : 0.1;
  const el = document.getElementById("swapGbpEstimate");
  if (el) el.textContent = `£${(amt * price).toFixed(2)}`;
}
async function executeSwap() {
  const amount = parseFloat(document.getElementById("swapAmountInput").value || "500");
  const endpoint = swapMode === "buy" ? "/api/swap" : "/api/swap/sell";
  const res = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ amount_nctr: amount }),
  });
  const data = await res.json();
  if (!res.ok) return showToast(data.error || "Transaction failed", "error");
  syncFromPayload(data);
  closeSwapModal();
  if (swapMode === "buy") {
    showToast(`Swapped £${data.swap.gbp_cost.toFixed(2)} → +${data.swap.amount_nctr} NCTR!`);
  } else {
    showToast(`Cashed out ${data.cashout.amount_nctr} NCTR → £${data.cashout.gbp_received.toFixed(2)} GBP!`);
  }
}

// Phantom Solana Wallet optional connection
async function connectPhantom() {
  if (window.solana && window.solana.isPhantom) {
    try {
      const resp = await window.solana.connect();
      const pubkey = resp.publicKey.toString();
      const res = await fetch("/api/wallet/connect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ wallet_address: pubkey }),
      });
      syncFromPayload(await res.json());
      showToast(`Connected Phantom Wallet: ${pubkey.slice(0, 6)}...${pubkey.slice(-4)}`);
    } catch (e) {
      showToast("Phantom connection cancelled.", "info");
    }
  } else {
    showToast("Using Embedded NECTAR Wallet (install Phantom extension to link a Solana address).", "info");
  }
}

// Gemini API Modal
function openApiModal() {
  document.getElementById("apiModal").classList.remove("hidden");
}
function closeApiModal() {
  document.getElementById("apiModal").classList.add("hidden");
}
async function saveGeminiKey() {
  const key = document.getElementById("geminiKeyInput").value.trim();
  const res = await fetch("/api/config/gemini-key", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ api_key: key }),
  });
  const data = await res.json();
  closeApiModal();
  await fetchState();
  showToast(data.gemini_configured ? "Live Gemini 2.5 Flash API activated!" : "Switched to Built-in Charter Engine (Demo Mode).");
}
async function clearGeminiKey() {
  document.getElementById("geminiKeyInput").value = "";
  await saveGeminiKey();
}

// Certificate Lightbox
function openCertModal(url, title) {
  document.getElementById("certModalTitle").textContent = title;
  document.getElementById("certModalImg").src = url;
  document.getElementById("certDownloadLink").href = url;
  document.getElementById("certModal").classList.remove("hidden");
}
function closeCertModal() {
  document.getElementById("certModal").classList.add("hidden");
}

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

document.addEventListener("DOMContentLoaded", () => {
  initGlobalTooltips();
  fetchState();
});
