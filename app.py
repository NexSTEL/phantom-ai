"""PHANTOM AI — API router + dashboard for Cloudflare Python Workers."""
from datetime import datetime, timezone
from urllib.parse import parse_qs

from hunter import get_token_pairs, scan_latest, kv_diagnostics, build_reference_profile, REFERENCE_TOKEN_MINT
from sentinel import assess, assess_pair
from overmind import analyze, analyze_pair

VERSION = "1.2.1 PUMP.FUN / PUMPSWAP MULTI-SOURCE HUNTER"
ALLOWED = {
    "eth": "ethereum",
    "ethereum": "ethereum",
    "bsc": "bsc",
    "bnb": "bsc",
    "sol": "solana",
    "solana": "solana",
}


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fmt_num(v, digits=0):
    if v is None:
        return "—"
    try:
        n = float(v)
    except (TypeError, ValueError):
        return "—"
    if digits == 0:
        if abs(n) >= 1_000_000:
            return f"${n/1_000_000:.2f}M"
        if abs(n) >= 1_000:
            return f"${n/1_000:.1f}k"
        return f"${n:.0f}"
    return f"{n:.{digits}f}"


HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#070b14">
<title>PHANTOM AI — Pump.fun / PumpSwap Intelligence</title>
<style>
:root{
  color-scheme:dark;
  --bg:#070a12;
  --panel:#0e1422;
  --panel2:#121a2b;
  --line:#1e2a40;
  --text:#e8eef9;
  --muted:#8b9bb4;
  --accent:#4fd6e8;
  --accent2:#7c6cf0;
  --green:#3ecf8e;
  --amber:#f0b429;
  --red:#f07178;
}
*{box-sizing:border-box}
body{
  margin:0;
  background:radial-gradient(ellipse at 20% -10%, #152038 0, transparent 50%), var(--bg);
  color:var(--text);
  font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
}
.wrap{max-width:1240px;margin:0 auto;padding:28px 20px 60px}
.top{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap;margin-bottom:24px}
.brandline{display:flex;gap:14px;align-items:center}
.logo{width:52px;height:52px;border-radius:12px;object-fit:cover}
.brand{font-size:28px;font-weight:800;letter-spacing:-0.5px}
.brand span{color:var(--accent)}
.sub{color:var(--muted);font-size:13.5px;margin-top:4px;max-width:520px;line-height:1.45}
.pill{border:1px solid var(--line);border-radius:999px;padding:6px 12px;color:var(--muted);font-size:12px;background:#0c1220}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:20px 0}
.card,.panel{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:16px 18px}
.metric{font-size:26px;font-weight:750;margin-top:4px;color:var(--text)}
.label{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.08em}
.agents{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:16px 0 24px}
.agent{border:1px solid var(--line);background:var(--panel2);border-radius:14px;padding:16px}
.agent b{display:block;margin-bottom:6px;color:var(--accent);font-size:15px}
.agent small{color:var(--muted);line-height:1.45;font-size:13px}
.controls{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:16px 0}
button{background:#152033;border:1px solid var(--line);color:var(--text);padding:11px 18px;border-radius:12px;font-weight:650;font-size:14px;cursor:pointer}
button.primary{background:linear-gradient(90deg,#1a6a8a,#2a4a9c);border:0;color:#fff}
button:disabled{opacity:.5;cursor:wait}
.status{color:var(--muted);font-size:13px}
.tablewrap{overflow:auto;border:1px solid var(--line);border-radius:16px;background:var(--panel)}
table{width:100%;border-collapse:collapse;min-width:720px}
th,td{padding:12px 14px;text-align:left;border-bottom:1px solid var(--line);font-size:13px;vertical-align:middle}
th{color:var(--muted);font-weight:600;background:#0c1422;position:sticky;top:0}
.tag{display:inline-block;padding:4px 9px;border-radius:99px;background:#1a2a40;font-size:11.5px;font-weight:650}
.token{display:flex;align-items:center;gap:10px}
.tokenlogo{width:32px;height:32px;border-radius:50%;background:#1a2a40;display:grid;place-items:center;overflow:hidden;font-size:11px;font-weight:700}
.tokenlogo img{width:100%;height:100%;object-fit:cover}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:11.5px;color:var(--muted)}
details.rowdetail summary{cursor:pointer;color:var(--accent);font-size:12.5px}
.detailbox{margin-top:10px;padding:14px;border-radius:12px;background:#0a101c;border:1px solid var(--line);display:grid;gap:12px;grid-template-columns:1fr 1fr}
.detailbox h4{margin:0 0 6px;font-size:12px;color:var(--accent);text-transform:uppercase;letter-spacing:.05em}
.detailbox p,.detailbox li{margin:0;color:var(--muted);font-size:12.5px;line-height:1.5}
.note{color:var(--muted);font-size:12.5px;line-height:1.55;margin-top:20px}
.refbox{margin:16px 0;padding:16px 18px;border-radius:16px;border:1px solid var(--line);background:var(--panel2)}
.refbox b{color:var(--accent2)}
@media(max-width:900px){
  .grid{grid-template-columns:repeat(2,1fr)}
  .agents{grid-template-columns:1fr}
  .detailbox{grid-template-columns:1fr}
  .brand{font-size:22px}
}
@media(max-width:560px){.grid{grid-template-columns:1fr 1fr}}
</style>
</head>
<body>
<main class="wrap">
<header class="top">
  <div class="brandline">
    <svg class="logo" viewBox="0 0 64 64" aria-label="PHANTOM AI">
      <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#4fd6e8"/><stop offset="1" stop-color="#3ecf8e"/></linearGradient></defs>
      <path d="M32 4 56 18v28L32 60 8 46V18Z" fill="#0e1520" stroke="url(#g)" stroke-width="2.5"/>
      <text x="32" y="40" text-anchor="middle" font-size="22" font-weight="800" fill="url(#g)" font-family="system-ui">P</text>
    </svg>
    <div>
      <div class="brand">PHANTOM <span>AI</span></div>
      <div class="sub">Multi-source Solana token scanner. HUNTER discovers post-migration Pump.fun tokens and active DEX pairs. SENTINEL scores market risk. OVERMIND scores narrative potential from metadata. Heuristics only — not investment advice.</div>
    </div>
  </div>
  <div class="pill" id="verpill">v1.0.0</div>
</header>

<section class="grid">
  <div class="card"><div class="label">Status</div><div class="metric" id="m-status">—</div></div>
  <div class="card"><div class="label">Candidates</div><div class="metric" id="m-candidates">—</div></div>
  <div class="card"><div class="label">New (history)</div><div class="metric" id="m-new">—</div></div>
  <div class="card"><div class="label">Sources / req</div><div class="metric" id="m-reqs">—</div></div>
</section>

<section class="agents">
  <div class="agent"><b>HUNTER</b><small>Wieloźródłowe odkrywanie tokenów Solana po migracji (Pump.fun boards + DexScreener + historia KV). Ranking bez losowania.</small></div>
  <div class="agent"><b>SENTINEL</b><small>Niezależna ocena ryzyka rynkowego: płynność, wolumen, flow, koncentracja, anomalie. Nie ocenia narracji.</small></div>
  <div class="agent"><b>OVERMIND</b><small>Niezależna ocena potencjału projektu i narracji na podstawie metadanych. Nie kasuje ostrzeżeń SENTINEL.</small></div>
</section>

<section class="howto panel">
  <div class="label" data-i18n="howto_title">How it works</div>
  <div class="howto-grid">
    <div>
      <b data-i18n="h1">1. Scan</b>
      <p data-i18n="h1d">HUNTER fetches Solana tokens that finished the Pump.fun bonding curve and are already on PumpSwap. It checks multiple sources, deduplicates and ranks by potential.</p>
    </div>
    <div>
      <b data-i18n="h2">2. Analysis</b>
      <p data-i18n="h2d">SENTINEL scores market risk (liquidity, volume, flow). OVERMIND scores the project and narrative from available metadata. The two are independent.</p>
    </div>
    <div>
      <b data-i18n="h3">3. Ranking</b>
      <p data-i18n="h3d">The list is always sorted from most promising (highest HUNTER score). Expand a row for details, time horizons and links.</p>
    </div>
  </div>
  <p class="note" style="margin-top:10px" data-i18n="disclaimer">These are heuristics, not investment advice. Missing data is marked as unavailable.</p>
</section>

<div class="controls">
  <button class="primary" id="btn-scan" data-i18n="scan">Scan now</button>
  
  <span class="status" id="status">Ready</span> <span class="status" id="countdown" style="margin-left:8px;color:#00ff41"></span>
</div>

<div class="tablewrap">
<table>
<thead>
<tr>
  <th>#</th>
  <th>Token</th>
  <th>HUNTER</th>
  <th>SENTINEL</th>
  <th>OVERMIND</th>
  <th>Horyzonty</th>
  <th>Rynek</th>
  <th>Nowość</th>
  <th>Szczegóły</th>
</tr>
</thead>
<tbody id="tbody">
<tr><td colspan="9" class="status">Kliknij „Scan now”, aby pobrać dane na żywo.</td></tr>
</tbody>
</table>
</div>

<p class="note">
  Lista 30 tokenów Solana, które przeszły bonding curve (complete) lub mają aktywną parę na DEX — czyli takie, przy których pojawia się zielony przycisk Buy na Pump.fun / PumpSwap / DexScreener.
  Mogą pochodzić z Pump.fun i z innych źródeł. Ranking od najbardziej obiecujących (recovery + narracja + aktywność).
  To heurystyki, nie porada inwestycyjna.
</p>
</main>
<script>
const $ = (id) => document.getElementById(id);
function setText(id, text){
  const el = $(id);
  if(el) el.textContent = text;
}
const tbody = $("tbody");

function tag(cls, text){ return `<span class="tag ${cls||""}">${text}</span>`; }
function esc(s){ return String(s??"").replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function money(v){
  if(v==null||v==="") return "—";
  const n=Number(v); if(!isFinite(n)) return "—";
  if(Math.abs(n)>=1e6) return "$"+(n/1e6).toFixed(2)+"M";
  if(Math.abs(n)>=1e3) return "$"+(n/1e3).toFixed(1)+"k";
  return "$"+n.toFixed(0);
}
function pct(v){ if(v==null||v==="") return "—"; const n=Number(v); return isFinite(n)? (n>0?"+":"")+n.toFixed(1)+"%":"—"; }

function upsidePct(t){
  // Heuristic that weights narrative quality and liquidity more heavily.
  const hs = Number(t.hunter_score) || 0;
  const narr = Number(t.narrative_score) || 0;
  const liq = Number(t.liquidity_usd) || 0;
  const h = t.horizon_scores || {};
  const short = (h.short_term_1_2d || {}).score || 0;
  const mid = (h.mid_term_3_7d || {}).score || 0;

  // Liquidity bonus (0-20)
  let liqBonus = 0;
  if (liq >= 100000) liqBonus = 20;
  else if (liq >= 25000) liqBonus = 14;
  else if (liq >= 5000) liqBonus = 8;
  else if (liq > 0) liqBonus = 3;

  let v = Math.round(
    hs * 0.30 +
    narr * 0.30 +
    short * 0.15 +
    mid * 0.15 +
    liqBonus * 0.10
  );
  if (v < 0) v = 0;
  if (v > 100) v = 100;
  return v;
}

function horizonsHtml(h){
  if(!h) return "—";
  const s=h.short_term_1_2d||{}, m=h.mid_term_3_7d||{}, l=h.longer_term_weeks||{};
  return `<div class="horizons">
    <div class="hz">S 1–2d <strong>${s.score??"—"}</strong></div>
    <div class="hz">M 3–7d <strong>${m.score??"—"}</strong></div>
    <div class="hz">L weeks <strong>${l.score??"—"}</strong></div>
  </div>`;
}

function liveChart(addr){
  if(!addr) return "";
  const url = `https://dexscreener.com/solana/${addr}?embed=1&theme=dark&trades=0&info=0`;
  return `<div style="margin:8px 0">
    <iframe src="${url}" style="width:100%;height:320px;border:1px solid #003300;border-radius:8px;background:#000" loading="lazy"></iframe>
  </div>`;
}

function detailHtml(item){
  const t=item.token||{}, s=item.sentinel||{}, o=item.overmind||{};
  const ref=t.reference_comparison||{};
  const missS=(s.missing_fields||[]).join(", ")||"brak";
  const missO=(o.missing_fields||[]).join(", ")||"brak";
  const warns=(s.warnings||[]).map(w=>`<li>${esc(w)}</li>`).join("")||"<li>Brak ostrzeżeń</li>";
  const support=(o.supporting_factors||[]).map(w=>`<li>${esc(w)}</li>`).join("")||"<li>—</li>";
  const risks=(o.risk_factors||[]).map(w=>`<li>${esc(w)}</li>`).join("")||"<li>—</li>";
  const refNotes=(ref.notes||[]).map(n=>`<li>${esc(n)}</li>`).join("")||"<li>Brak wymiarów do porównania lub profil referencyjny niedostępny</li>";
  const desc=t.project_description? esc(t.project_description).slice(0,800): "Brak opisu w źródle";
  return `<div class="detailbox">
    <div>
      <h4>SENTINEL (ryzyko)</h4>
      <p>Score <b>${s.risk_score??"—"}</b> · ${esc(s.risk_level||"")} · pewność ${esc(s.confidence||"")}</p>
      <ul>${warns}</ul>
      <p>Braki danych: ${esc(missS)}</p>
    </div>
    <div>
      <h4>OVERMIND (potencjał)</h4>
      <p>Score <b>${o.potential_score??"—"}</b> · ${esc(o.verdict||"")} · pewność ${esc(o.confidence||"")}</p>
      <p>Wspierające:</p><ul>${support}</ul>
      <p>Ryzyka projektowe:</p><ul>${risks}</ul>
      <p>Braki: ${esc(missO)}</p>
    </div>
    <div>
      <h4>Projekt / narracja</h4>
      ${liveChart(t.address||t.mint)}
      <p>${desc}</p>
      <p class="mono">${t.website?`<a href="${esc(t.website)}" target="_blank" rel="noopener">web</a> · `:""}${t.twitter?`<a href="${esc(t.twitter)}" target="_blank" rel="noopener">x</a> · `:""}${t.telegram?`<a href="${esc(t.telegram)}" target="_blank" rel="noopener">tg</a>`:""}</p>
      <p>Źródło: ${esc(t.source||"")} · ${esc(t.source_detail||"")}</p>
      <p><a href="${esc(t.url_dexscreener||'#')}" target="_blank" rel="noopener">DexScreener</a> · <a href="${esc(t.url_pump||'#')}" target="_blank" rel="noopener">Pump.fun</a></p>
    </div>
    <div>
      <h4>Porównanie z referencją</h4>
      <p>${ref.available? "Profil referencyjny dostępny": "Profil referencyjny niedostępny"} ${ref.reference_symbol? "("+esc(ref.reference_symbol)+")":""}</p>
      <ul>${refNotes}</ul>
      <p class="mono">${esc((ref.disclaimer||"").slice(0,160))}</p>
    </div>
  </div>`;
}

function render(data){
  setText("m-status", (data.hunter&&data.hunter.status)|| data.status || "—");
  setText("m-candidates", (data.hunter&&data.hunter.unique_candidates)!=null? data.hunter.unique_candidates : (data.analysis&&data.analysis.analyzed_count)|| "—");
  setText("m-new", (data.hunter&&data.hunter.stage_counts&&data.hunter.stage_counts.new_in_history)!=null? data.hunter.stage_counts.new_in_history : "—");
  setText("m-reqs", (data.hunter&&data.hunter.provider_request_count)!=null? data.hunter.provider_request_count : "—");
  setText("verpill", data.version || "v1.0.0");

  const ref=data.reference||{};
  setText("ref-sym", ref.available? (ref.symbol||"REF") : "REF (niedostępny)");
  setText("ref-mint", ref.mint||"");
  if(ref.available){
    setText("ref-meta", `Źródło: ${ref.source||"—"} · MC ${money(ref.market_cap_usd)} · Liq ${money(ref.liquidity_usd)} · Vol24h ${money(ref.volume_24h_usd)} · ${ref.fetched_at? new Date(ref.fetched_at*1000).toISOString():""}`);
  }else{
    setText("ref-meta", ref.error || "Nie udało się pobrać profilu referencyjnego");
  }

  const rows=(data.results||[])
    .map(item => ({...item, _up: upsidePct(item.token||{})}))
    .sort((a,b) => b._up - a._up)
    .slice(0, 30);
  if(!rows.length){
    tbody.innerHTML = `<tr><td colspan="9" class="error">No results. ${(data.hunter&&data.hunter.message)|| data.message|| ""}</td></tr>`;
    return;
  }
  tbody.innerHTML = rows.map((item,i)=>{
    const t=item.token||{};
    const s=item.sentinel||{};
    const o=item.overmind||{};
    const img=t.image_uri? `<img src="${esc(t.image_uri)}" alt="" loading="lazy" onerror="this.remove()">`: (t.symbol||"?").slice(0,3);
    return `<tr>
      <td>${i+1}</td>
      <td><div class="token"><div class="tokenlogo">${img}</div><div><b>${esc(t.symbol||"?")}</b><div class="mono">${esc((t.address||"").slice(0,6))}…${esc((t.address||"").slice(-4))}</div></div></div></td>
      <td>${tag(t.hunter_category, (t.hunter_score??"—")+" · "+(t.hunter_category||""))}<br><span class="tag" style="background:#14532d;color:#86efac;margin-top:4px">${item._up ?? upsidePct(t)}%</span></td>
      <td>${tag(s.risk_level, (s.risk_level||"—")+" ("+(s.risk_score??"—")+")")}</td>
      <td>${tag(o.verdict, (o.verdict||"—")+" ("+(o.potential_score??"—")+")")}</td>
      <td>${horizonsHtml(t.horizon_scores)}</td>
      <td>MC ${money(t.market_cap_usd)}<br>Liq ${money(t.liquidity_usd)}<br>Vol ${money(t.volume_24h_usd)} · ${pct(t.price_change_24h)}</td>
      <td>${tag(t.novelty, t.novelty||"—")}${t.score_delta!=null? `<div class="mono">Δ ${t.score_delta}</div>`:""}</td>
      <td><details class="rowdetail"><summary>rozwiń</summary>${detailHtml(item)}</details></td>
    </tr>`;
  }).join("");
}


const i18n = {
  pl: {
    scan: "Scan now",
    status_ready: "Ready",
    status_scanning: "Skanowanie…",
    placeholder: "Kliknij „Scan now”, aby pobrać dane na żywo.",
    ref_loading: "Ładowanie profilu referencyjnego…",
    results: "wyników",
    howto_title: "How it works",
    h1: "1. Scan",
    h1d: "HUNTER fetches Solana tokens that finished the Pump.fun bonding curve and are already on PumpSwap. It checks multiple sources, deduplicates and ranks by potential.",
    h2: "2. Analysis",
    h2d: "SENTINEL scores market risk (liquidity, volume, flow). OVERMIND scores the project and narrative from available metadata. The two are independent.",
    h3: "3. Ranking",
    h3d: "The list is always sorted from most promising (highest HUNTER score). Expand a row for details, time horizons and links.",
    disclaimer: "These are heuristics, not investment advice. Missing data is marked as unavailable."
  },
  en: {
    scan: "Scan now",
    status_ready: "Ready",
    status_scanning: "Scanning…",
    placeholder: "Click “Scan now” to fetch live data.",
    ref_loading: "Loading reference profile…",
    results: "results",
    howto_title: "How it works",
    h1: "1. Scan",
    h1d: "HUNTER fetches Solana tokens that finished the Pump.fun bonding curve and are already on PumpSwap. It checks multiple sources, deduplicates and ranks by potential.",
    h2: "2. Analysis",
    h2d: "SENTINEL scores market risk (liquidity, volume, flow). OVERMIND scores the project and narrative from available metadata. The two are independent.",
    h3: "3. Ranking",
    h3d: "The list is always sorted from most promising (highest HUNTER score). Expand a row for details, time horizons and links.",
    disclaimer: "These are heuristics, not investment advice. Missing data is marked as unavailable."
  }
};
let lang = localStorage.getItem("phantom-lang") || "pl";
function t(key){ return (i18n[lang]||i18n.pl)[key] || key; }
function applyLang(){
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const k = el.getAttribute("data-i18n");
    if(t(k)) el.textContent = t(k);
  });
  setText("btn-lang", lang === "pl" ? "EN" : "PL");
  document.documentElement.lang = lang;
}
if($("btn-lang")) $("btn-lang").addEventListener("click", () => {
  lang = lang === "pl" ? "en" : "pl";
  localStorage.setItem("phantom-lang", lang);
  applyLang();
});
applyLang();

async function scan(){
  const limit=30;
  const btn = $("btn-scan"); if(btn) btn.disabled=true;
  setText("status", "Skanowanie…");
  try{
    const r=await fetch("/api/hunt?limit="+encodeURIComponent(limit));
    const data=await r.json();
    if(!r.ok){ throw new Error(data.error||data.message||("HTTP "+r.status)); }
    render(data);
    setText("status", "OK · "+(data.timestamp||"")+" · cache="+(data.hunter&&data.cache|| data.cache||"live"));
  }catch(e){
    setText("status", "Błąd: "+e.message);
    tbody.innerHTML=`<tr><td colspan="9" class="error">${esc(e.message)}</td></tr>`;
  }finally{
    if(btn) btn.disabled=false;
  }
}
if($("btn-scan")) $("btn-scan").addEventListener("click", scan);

// Auto-scan on load
scan();

// Auto-refresh roughly every 30s with slight randomness so it feels live
function scheduleRefresh(){
  const jitter = Math.random() * 10000 - 5000;
  const delay = 30000 + jitter;
  setTimeout(() => {
    scan().finally(scheduleRefresh);
  }, Math.max(20000, delay));
}
scheduleRefresh();

// Auto-refresh roughly every 30s with slight randomness
function scheduleRefresh(){
  const jitter = Math.random() * 10000 - 5000;
  const delay = 30000 + jitter;
  setTimeout(() => {
    scan().finally(scheduleRefresh);
  }, Math.max(20000, delay));
}
scheduleRefresh();

scan();
</script>
</body>
</html>
"""


def _analyze_token(token: dict) -> dict:
    """Run independent SENTINEL + OVERMIND on a HUNTER token dict."""
    return {
        "token": token,
        "sentinel": assess(token),
        "overmind": analyze(token),
    }


def _analyze_pair(pair: dict) -> dict:
    return {
        "pair": pair,
        "sentinel": assess_pair(pair),
        "overmind": analyze_pair(pair),
    }


async def dispatch(path: str, query: str):
    params = parse_qs(query or "")
    path = (path or "/").rstrip("/") or "/"

    if path in ("/", "/index", "/index.html"):
        return HTML, 200, "text/html; charset=utf-8"

    if path == "/health":
        kv = await kv_diagnostics()
        return {
            "system": "PHANTOM AI",
            "version": VERSION,
            "status": "ok",
            "timestamp": _now(),
            "kv": kv,
        }, 200, "application/json; charset=utf-8"

    if path == "/api/agents":
        return {
            "system": "PHANTOM AI",
            "version": VERSION,
            "agents": [
                {
                    "id": "HUNTER",
                    "role": "Multi-source discovery of graduated Solana Pump.fun / PumpSwap tokens",
                    "sources": ["pump.fun boards (movers,new)", "DexScreener boosts+pairs", "GeckoTerminal new pools (aux)", "KV history"],
                },
                {
                    "id": "SENTINEL",
                    "role": "Independent market-structure risk screen",
                    "inputs": ["liquidity", "volume", "flow", "concentration", "age", "anomalies"],
                },
                {
                    "id": "OVERMIND",
                    "role": "Independent project / narrative / community potential screen",
                    "inputs": ["description metadata", "links presence", "replies", "holders", "narrative cues"],
                },
            ],
            "reference_token": REFERENCE_TOKEN_MINT,
            "timestamp": _now(),
        }, 200, "application/json; charset=utf-8"

    if path == "/api/reference":
        ref = await build_reference_profile()
        return {
            "system": "PHANTOM AI",
            "reference": ref,
            "timestamp": _now(),
            "notice": "Reference profile is for feature comparison only and never receives a ranking bonus.",
        }, 200, "application/json; charset=utf-8"

    if path == "/api/hunt":
        try:
            limit = int((params.get("limit") or ["30"])[0])
        except ValueError:
            limit = 30
        limit = max(1, min(limit, 50))
        scan = await scan_latest(limit=limit)
        tokens = scan.get("tokens") or []
        results = []
        failures = []
        for token in tokens:
            try:
                results.append(_analyze_token(token))
            except Exception as exc:
                failures.append({"address": token.get("address"), "error": str(exc)[:160]})

        risks, verdicts = {}, {}
        for item in results:
            k = item["sentinel"].get("risk_level")
            risks[k] = risks.get(k, 0) + 1
            k = item["overmind"].get("verdict")
            verdicts[k] = verdicts.get(k, 0) + 1

        return {
            "system": "PHANTOM AI",
            "version": VERSION,
            "source": scan.get("source"),
            "timestamp": _now(),
            "cache": scan.get("cache"),
            "hunter": {
                "status": scan.get("status"),
                "results_count": len(tokens),
                "provider_request_count": scan.get("provider_request_count"),
                "unique_candidates": scan.get("unique_candidates"),
                "stage_counts": scan.get("stage_counts"),
                "stage_meta": scan.get("stage_meta"),
                "selection_method": scan.get("selection_method"),
                "message": scan.get("message"),
            },
            "reference": scan.get("reference"),
            "analysis": {
                "requested": len(tokens),
                "analyzed_count": len(results),
                "failed_count": len(failures),
                "sentinel_risk_counts": risks,
                "overmind_verdict_counts": verdicts,
            },
            "results": results,
            "failures": failures,
            "notice": (
                "Global heuristic ranking only; not a prediction or investment advice. "
                "SENTINEL and OVERMIND are independent — a positive OVERMIND verdict does not clear SENTINEL warnings."
            ),
        }, 200, "application/json; charset=utf-8"

    if path.startswith("/api/token/"):
        addr = path[len("/api/token/") :]
        raw = (params.get("chain_id") or ["sol"])[0].lower()
        if raw not in ALLOWED:
            return {"error": "Unsupported network. Use sol, eth or bsc."}, 400, "application/json; charset=utf-8"
        try:
            pairs = await get_token_pairs(addr, ALLOWED[raw])
        except Exception as exc:
            return {"error": str(exc)[:220]}, 502, "application/json; charset=utf-8"
        return {
            "system": "PHANTOM AI",
            "source": "DexScreener",
            "results_count": len(pairs),
            "results": [_analyze_pair(p) for p in pairs[:10]],
            "timestamp": _now(),
        }, 200, "application/json; charset=utf-8"

    return {"error": "Not found"}, 404, "application/json; charset=utf-8"
