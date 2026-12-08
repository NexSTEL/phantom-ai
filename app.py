"""PHANTOM AI — API router + dashboard for Cloudflare Python Workers."""
from datetime import datetime, timezone
from urllib.parse import parse_qs

from hunter import get_token_pairs, scan_latest, kv_diagnostics, build_reference_profile, REFERENCE_TOKEN_MINT
from sentinel import assess, assess_pair
from overmind import analyze, analyze_pair

VERSION = "1.1.2 PUMP.FUN / PUMPSWAP MULTI-SOURCE HUNTER"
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
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#070b14">
<title>PHANTOM AI — Pump.fun / PumpSwap Intelligence</title>
<style>
:root{
  color-scheme:dark;
  --bg:#000000;--panel:#001100;--panel2:#001800;--line:#003300;
  --green:#00ff41;--green-dim:#00aa22;
  --text:#00ff41;--muted:#008f11;
  --muted:#00aa22;--text:#00ff41;--cyan:#00ff41;--green:#00ff41;
  --amber:#f0b429;--red:#f07178;--purple:#a78bfa;
}
*{box-sizing:border-box}
body{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;color:#00ff41;background:#000;margin:0} .wrap{position:relative;z-index:1}
.wrap{max-width:1280px;margin:0 auto;padding:20px 18px 48px}
.top{display:flex;justify-content:space-between;align-items:flex-start;gap:14px;flex-wrap:wrap;margin-bottom:18px}
.brandline{display:flex;gap:12px;align-items:center}
.logo{width:46px;height:46px;flex:none}
.brand{font-size:24px;font-weight:900;letter-spacing:1.5px}
.brand span{color:#00ff41}
.sub{color:var(--muted);font-size:12.5px;margin-top:2px}
.pill{border:1px solid var(--line);border-radius:999px;padding:7px 12px;color:var(--muted);font-size:12px;background:#0c1422}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:11px;margin:16px 0}
.card,.panel{background:#001100;border:1px solid #003300;border-radius:14px;padding:14px 16px;color:#00ff41}
.metric{font-size:24px;font-weight:800;margin-top:4px}
.label{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.08em}
.agents{display:grid;grid-template-columns:repeat(3,1fr);gap:11px;margin:12px 0 18px}
.agent{border:1px solid var(--line);background:#0d1524;border-radius:12px;padding:13px}
.agent b{display:block;margin-bottom:4px;color:var(--cyan)}
.agent small{color:var(--muted);line-height:1.4}
.controls{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:12px 0}
button,select{background:#172338;border:1px solid #2f4563;color:var(--text);padding:10px 14px;border-radius:10px;font-weight:650;font-size:13px}
button{cursor:pointer}button.primary{background:#003300;border:1px solid #00ff41;color:#00ff41}
button:disabled{opacity:.55;cursor:wait}
.status{color:var(--muted);font-size:12.5px}
.tablewrap{overflow:auto;border:1px solid var(--line);border-radius:14px;background:#0b1220}
table{width:100%;border-collapse:collapse;min-width:980px}
th,td{text-align:left;padding:11px 10px;border-bottom:1px solid var(--line);font-size:12.5px;vertical-align:top}
th{color:var(--muted);font-weight:600;position:sticky;top:0;background:#0e1828}
.tag{display:inline-block;padding:3px 8px;border-radius:99px;background:#1a2a40;font-size:11px;font-weight:650}
.LOW,.INTERESTING,.BREAKOUT,.EARLY\ GEM,.NEW{color:var(--green)}
.MEDIUM,.WATCH,.MOMENTUM,.SEEN{color:var(--amber)}
.HIGH,.AVOID,.LOW\ SIGNAL{color:var(--red)}
.token{display:flex;align-items:center;gap:8px;min-width:140px}
.tokenlogo{width:30px;height:30px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(135deg,#164c68,#26345c);border:1px solid #3d5f7a;color:#b8f5ff;font-size:10px;font-weight:800;flex:none;overflow:hidden}
.tokenlogo img{width:100%;height:100%;object-fit:cover}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:11px;color:var(--muted)}
details.rowdetail{border:0;padding:0;margin:0;background:transparent}
details.rowdetail summary{cursor:pointer;color:var(--cyan);font-size:12px;list-style:none}
.detailbox{margin-top:8px;padding:12px;border-radius:10px;background:#0a101c;border:1px solid var(--line);display:grid;gap:10px;grid-template-columns:1fr 1fr}
.detailbox h4{margin:0 0 4px;font-size:12px;color:var(--cyan);text-transform:uppercase;letter-spacing:.06em}
.detailbox p,.detailbox li{margin:0;color:var(--muted);font-size:12px;line-height:1.5}
.howto{margin:16px 0}
.howto-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:10px}
.howto b{color:var(--cyan);font-size:13px}
.howto p{color:var(--muted);font-size:12.5px;margin:4px 0 0;line-height:1.45}
.note{color:var(--muted);font-size:12px;line-height:1.55;margin-top:16px}
@media(max-width:760px){.howto-grid{grid-template-columns:1fr}}
.error{color:var(--red)}
a{color:var(--cyan);text-decoration:none}a:hover{text-decoration:underline}
.refbox{margin:14px 0;padding:14px 16px;border-radius:14px;border:1px solid #2a3f5c;background:linear-gradient(135deg,#101b2d,#0c1524)}
.refbox b{color:var(--purple)}
.horizons{display:flex;gap:8px;flex-wrap:wrap}
.hz{padding:6px 10px;border-radius:8px;background:#132033;border:1px solid #2a3f58;font-size:11.5px}
.hz strong{color:var(--text)}
@media(max-width:900px){
  .grid{grid-template-columns:repeat(2,1fr)}
  .agents{grid-template-columns:1fr}
  .detailbox{grid-template-columns:1fr}
  .brand{font-size:20px}
}
@media(max-width:560px){.grid{grid-template-columns:1fr 1fr}}
</style>
</head>
<body>
<main class="wrap">
<header class="top">
  <div class="brandline">
    <svg class="logo" viewBox="0 0 64 64" aria-label="PHANTOM AI">
      <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#00ff41"/><stop offset="1" stop-color="#008f11"/></linearGradient></defs>
      <path d="M32 3 57 17v30L32 61 7 47V17Z" fill="#001100" stroke="#00ff41" stroke-width="2.5"/>
      <path d="M32 16c-6 0-10 4-10 9v8c0 2 1 4 3 5l-2 6h18l-2-6c2-1 3-3 3-5v-8c0-5-4-9-10-9z" fill="#00ff41"/>
      <circle cx="28" cy="22" r="1.5" fill="#000"/><circle cx="36" cy="22" r="1.5" fill="#000"/>
    </svg>
    <div>
      <div class="brand">PHANTOM <span>AI</span></div>
      <div class="sub">PHANTOM AI to wieloźródłowy skaner tokenów Solana. HUNTER odkrywa projekty po migracji z Pump.fun oraz aktywne pary z DexScreener i GeckoTerminal. SENTINEL niezależnie ocenia ryzyko rynkowe (płynność, wolumen, flow). OVERMIND ocenia potencjał narracyjny i footprint projektu na podstawie metadanych. Ranking oparty na transparentnych heurystykach — nie jest rekomendacją inwestycyjną.</div>
    </div>
  </div>
  <div class="pill" id="verpill">v1.0.0</div>
</header>

<section class="grid">
  <div class="card"><div class="label">Status</div><div class="metric" id="m-status">—</div></div>
  <div class="card"><div class="label">Kandydaci</div><div class="metric" id="m-candidates">—</div></div>
  <div class="card"><div class="label">Nowe (historia)</div><div class="metric" id="m-new">—</div></div>
  <div class="card"><div class="label">Źródła / req</div><div class="metric" id="m-reqs">—</div></div>
</section>

<section class="agents">
  <div class="agent"><b>HUNTER</b><small>Wieloźródłowe odkrywanie tokenów Solana po migracji (Pump.fun boards + DexScreener + historia KV). Ranking bez losowania.</small></div>
  <div class="agent"><b>SENTINEL</b><small>Niezależna ocena ryzyka rynkowego: płynność, wolumen, flow, koncentracja, anomalie. Nie ocenia narracji.</small></div>
  <div class="agent"><b>OVERMIND</b><small>Niezależna ocena potencjału projektu i narracji na podstawie metadanych. Nie kasuje ostrzeżeń SENTINEL.</small></div>
</section>

<section class="howto panel">
  <div class="label" data-i18n="howto_title">Jak to działa</div>
  <div class="howto-grid">
    <div>
      <b data-i18n="h1">1. Skan</b>
      <p data-i18n="h1d">HUNTER pobiera tokeny Solana, które zakończyły bonding curve na Pump.fun i są już na PumpSwap. Szuka w kilku źródłach, deduplikuje i sortuje od najwyższego potencjału.</p>
    </div>
    <div>
      <b data-i18n="h2">2. Ocena</b>
      <p data-i18n="h2d">SENTINEL ocenia ryzyko rynkowe (płynność, wolumen, flow). OVERMIND ocenia projekt i narrację na podstawie dostępnych metadanych. Oceny są niezależne.</p>
    </div>
    <div>
      <b data-i18n="h3">3. Ranking</b>
      <p data-i18n="h3d">Lista jest zawsze posortowana od najbardziej obiecujących (wyższy HUNTER score). Kliknij „rozwiń”, żeby zobaczyć szczegóły, horyzonty czasowe i linki.</p>
    </div>
  </div>
  <p class="note" style="margin-top:10px" data-i18n="disclaimer">To heurystyki, nie rekomendacje inwestycyjne. Brakujące dane są oznaczane jako niedostępne.</p>
</section>

<div class="controls">
  <button class="primary" id="btn-scan" data-i18n="scan">Skanuj teraz</button>
  <button id="btn-lang" style="padding:10px 16px;font-size:14px;font-weight:700;border:1px solid #00ff41;background:#001100;color:#00ff41">EN</button>
  <span class="status" id="status">Gotowy</span>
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
<tr><td colspan="9" class="status">Kliknij „Skanuj teraz”, aby pobrać dane na żywo.</td></tr>
</tbody>
</table>
</div>

<p class="note">
  Lista 30 tokenów Solana, które przeszły bonding curve (complete) lub mają aktywną parę na DEX — czyli takie, przy których pojawia się zielony przycisk Buy na Pump.fun / PumpSwap / DexScreener.
  Mogą pochodzić z Pump.fun i z innych źródeł. Ranking od najbardziej obiecujących (recovery + narracja + aktywność).
  To heurystyki, nie porada inwestycyjna.
</p>
</main>
<canvas id="matrix" style="position:fixed;top:0;left:0;width:100%;height:100%;pointer-events:none;z-index:0;opacity:0.15"></canvas>
<script>
const canvas = document.getElementById("matrix");
const ctx = canvas.getContext("2d");
function resize(){ canvas.width = window.innerWidth; canvas.height = window.innerHeight; }
resize(); window.addEventListener("resize", resize);
const chars = "01アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン";
const fontSize = 14;
let drops = Array(Math.floor(canvas.width / fontSize)).fill(1);
function draw(){
  ctx.fillStyle = "rgba(0,0,0,0.05)";
  ctx.fillRect(0,0,canvas.width,canvas.height);
  ctx.fillStyle = "#00ff41";
  ctx.font = fontSize + "px monospace";
  for(let i=0;i<drops.length;i++){
    const text = chars[Math.floor(Math.random()*chars.length)];
    ctx.fillText(text, i*fontSize, drops[i]*fontSize);
    if(drops[i]*fontSize > canvas.height && Math.random() > 0.975) drops[i] = 0;
    drops[i]++;
  }
}
setInterval(draw, 50);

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
  // Heuristic 0-100 "szansa wzrostu" from available scores. Not a calibrated probability.
  const hs = Number(t.hunter_score) || 0;
  const h = t.horizon_scores || {};
  const short = (h.short_term_1_2d || {}).score || 0;
  const mid = (h.mid_term_3_7d || {}).score || 0;
  let v = Math.round(hs * 0.45 + short * 0.35 + mid * 0.20);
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
    tbody.innerHTML = `<tr><td colspan="9" class="error">Brak wyników. ${(data.hunter&&data.hunter.message)|| data.message|| ""}</td></tr>`;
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
    scan: "Skanuj teraz",
    status_ready: "Gotowy",
    status_scanning: "Skanowanie…",
    placeholder: "Kliknij „Skanuj teraz”, aby pobrać dane na żywo.",
    ref_loading: "Ładowanie profilu referencyjnego…",
    results: "wyników",
    howto_title: "Jak to działa",
    h1: "1. Skan",
    h1d: "HUNTER pobiera tokeny Solana, które zakończyły bonding curve na Pump.fun i są już na PumpSwap. Szuka w kilku źródłach, deduplikuje i sortuje od najwyższego potencjału.",
    h2: "2. Ocena",
    h2d: "SENTINEL ocenia ryzyko rynkowe (płynność, wolumen, flow). OVERMIND ocenia projekt i narrację na podstawie dostępnych metadanych. Oceny są niezależne.",
    h3: "3. Ranking",
    h3d: "Lista jest zawsze posortowana od najbardziej obiecujących (wyższy HUNTER score). Kliknij „rozwiń”, żeby zobaczyć szczegóły, horyzonty czasowe i linki.",
    disclaimer: "To heurystyki, nie rekomendacje inwestycyjne. Brakujące dane są oznaczane jako niedostępne."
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
