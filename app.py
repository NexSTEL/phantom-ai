"""PHANTOM AI 0.4.9 VIP — network-native token discovery."""
from datetime import datetime, timezone
from urllib.parse import parse_qs
from hunter import get_token_pairs, scan_latest, kv_diagnostics
from sentinel import assess_pair
from overmind import analyze_pair

VERSION = "0.4.19 PUMP.FUN NARRATIVE PROJECT HUNTER"
ALLOWED = {"eth":"ethereum","ethereum":"ethereum","bsc":"bsc","bnb":"bsc","sol":"solana","solana":"solana"}

HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#080d18"><title>PHANTOM AI — DEX Intelligence</title>
<style>
:root{color-scheme:dark;--bg:#080d18;--panel:#111a2b;--line:#273650;--muted:#91a1bb;--text:#edf3ff;--cyan:#5be1ef;--green:#4ade80;--amber:#fbbf24;--red:#fb7185}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 18% 0%,#1b3153 0,transparent 42%),var(--bg);color:var(--text);font:15px system-ui,-apple-system,Segoe UI,sans-serif}
.wrap{max-width:1220px;margin:auto;padding:22px}.top{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}
.brandline{display:flex;align-items:center;gap:12px}.logo{width:48px;height:48px;flex:none}.brand{font-size:25px;font-weight:900;letter-spacing:2px}.brand span{color:var(--cyan)}.sub{color:var(--muted);font-size:13px;margin-top:3px}
.pill{border:1px solid var(--line);border-radius:999px;padding:8px 12px;color:var(--muted);font-size:12px}
button,select{background:#17243a;border:1px solid #344763;color:var(--text);padding:11px 14px;border-radius:10px;font-weight:650}
button{cursor:pointer}button.primary{background:linear-gradient(90deg,#087e9a,#176c9c);border:0}button:disabled{opacity:.5;cursor:wait}
.lang{display:flex;gap:6px}.lang button{padding:7px 10px}.lang .active{border-color:var(--cyan);color:var(--cyan)}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:22px 0}.card,.panel{background:linear-gradient(145deg,#131e32,#0e1727);border:1px solid var(--line);border-radius:16px;padding:17px}
.metric{font-size:27px;font-weight:800;margin-top:7px}.label{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:1px}
.agents{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:12px 0 20px}.agent{border:1px solid var(--line);background:#101a2b;border-radius:13px;padding:15px}.agent b{display:block;margin-bottom:6px}.agent small{color:var(--muted);line-height:1.45}
.controls{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:15px 0}.status{color:var(--muted);font-size:13px}
.tablewrap{overflow:auto}table{width:100%;border-collapse:collapse;min-width:850px}th,td{text-align:left;padding:12px 10px;border-bottom:1px solid var(--line);font-size:13px}th{color:var(--muted);font-weight:600}
.tag{display:inline-block;padding:4px 8px;border-radius:99px;background:#1e3048;font-size:11px}.LOW,.INTERESTING,.BREAKOUT,.EARLY\ GEM{color:var(--green)}.MEDIUM,.WATCH{color:var(--amber)}.HIGH,.AVOID{color:var(--red)}
.token{display:flex;align-items:center;gap:9px;min-width:160px}.tokenlogo{width:32px;height:32px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(135deg,#164c68,#26345c);border:1px solid #42627e;color:#b8f5ff;font-size:11px;font-weight:800;flex:none}
details{border:1px solid var(--line);background:#0e1727;border-radius:14px;padding:15px 17px;margin:12px 0}summary{cursor:pointer;font-weight:750}details p,details li{color:var(--muted);line-height:1.6}details h3{font-size:14px;margin-bottom:4px;color:var(--text)}.chainchips{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}.chainchip{border:1px solid #31516b;background:#12243a;color:#c9f8ff;padding:7px 11px;border-radius:999px;font-size:12px}
.note{color:var(--muted);font-size:12px;line-height:1.55;margin-top:18px}.error{color:var(--red)}a{color:var(--cyan)}
@media(max-width:760px){.wrap{padding:14px}.grid{grid-template-columns:repeat(2,1fr)}.agents{grid-template-columns:1fr}.brand{font-size:21px}.logo{width:42px;height:42px}}
</style></head><body><main class="wrap">
<header class="top"><div class="brandline">
<svg class="logo" viewBox="0 0 64 64" role="img" aria-label="PHANTOM AI logo"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#65f0ee"/><stop offset="1" stop-color="#4779ff"/></linearGradient></defs><path d="M32 3 57 17v30L32 61 7 47V17Z" fill="#10223a" stroke="url(#g)" stroke-width="2.5"/><path d="m18 43 8-24h8l-8 24zm13 0 8-24h8l-8 24z" fill="url(#g)"/><path d="M22 32h20" stroke="#d7fbff" stroke-width="2.5" stroke-linecap="round"/></svg>
<div><div class="brand">PHANTOM <span>AI</span></div><div class="sub" data-i18n="tagline">DEX market intelligence · HUNTER / SENTINEL / OVERMIND</div></div></div>
<div style="display:flex;align-items:center;gap:9px;flex-wrap:wrap"><div class="lang"><button id="en" class="active">EN</button><button id="pl">PL</button></div><div class="pill" id="health">Connecting…</div></div></header>
<section class="grid">
<div class="card"><div class="label" data-i18n="found">Tokens found</div><div class="metric" id="mTokens">—</div></div>
<div class="card"><div class="label" data-i18n="analyzed">Analyzed</div><div class="metric" id="mAnalyzed">—</div></div>
<div class="card"><div class="label" data-i18n="highrisk">High risk</div><div class="metric" id="mHigh">—</div></div>
<div class="card"><div class="label" data-i18n="datasource">Data source</div><div class="metric" style="font-size:20px">Pump.fun</div></div>
</section>
<section class="agents">
<div class="agent"><b>⌕ HUNTER</b><small data-i18n="hunterdesc">Ranks migrated Pump.fun coins using market momentum, project footprint and narrative signals.</small></div>
<div class="agent"><b>◈ SENTINEL</b><small data-i18n="sentineldesc">Screens liquidity, 24-hour volume and price volatility.</small></div>
<div class="agent"><b>✧ OVERMIND</b><small data-i18n="overminddesc">Combines market signals into a transparent heuristic verdict.</small></div>
</section>
<section class="panel">
<div class="top"><div><b data-i18n="scanner">Market scanner</b><div class="sub" data-i18n="scannersub">Scan migrated Pump.fun coins and rank the strongest opportunities.</div></div>
<div class="controls"><span class="pill" aria-label="Fixed scan size">20 top tokens · PumpSwap only</span>
<button class="primary" id="run" data-i18n="run">RUN SCAN</button></div></div>
<div class="status" id="status" data-i18n="ready">Ready. Run a global scan across all supported networks.</div>
</section>
<section class="panel" style="margin-top:14px"><div class="top"><b data-i18n="results">Analysis results</b><span class="pill" id="stamp" data-i18n="noscan">No scan yet</span></div>
<div class="tablewrap"><table><thead><tr><th data-i18n="token">Rank / token</th><th>Network</th><th data-i18n="price">Price USD</th><th data-i18n="liquidity">Liquidity</th><th data-i18n="volume">24h volume</th><th data-i18n="change">24h change</th><th>HUNTER</th><th>PROJECT</th><th>OUTLOOK</th><th>SENTINEL</th><th>OVERMIND</th><th>DEX</th></tr></thead><tbody id="rows"><tr><td colspan="12" class="status" data-i18n="empty">No data yet. Run a scan.</td></tr></tbody></table></div></section>
<section style="margin-top:18px"><h2 style="font-size:19px" data-i18n="guide">PHANTOM AI — user guide</h2>
<details open><summary data-i18n="what">What is PHANTOM AI?</summary><p data-i18n="whatp">PHANTOM AI is a DEX market-screening dashboard. It collects public pool data from Pump.fun and runs three focused analysis stages. It helps organize market signals; it does not predict prices or guarantee a token is safe.</p></details>
<details><summary data-i18n="how">How does the analysis work?</summary>
<h3>1. HUNTER</h3><p data-i18n="howhunter">Fetches one bounded list of completed Pump.fun coins migrated to PumpSwap. Stablecoins are excluded; candidates are scored using available market cap, volume, trade count and token age.</p>
<h3>2. SENTINEL</h3><p data-i18n="howsentinel">Calculates a heuristic risk score from reported liquidity, 24-hour volume, 24-hour price movement and volume relative to liquidity. It labels the result LOW, MEDIUM or HIGH and lists triggered warnings.</p>
<h3>3. OVERMIND</h3><p data-i18n="howovermind">Combines liquidity, volume and price-movement thresholds into INTERESTING, WATCH or AVOID, plus a confidence label. This is a rule-based market screen, not an AI smart-contract audit.</p></details>
<details><summary data-i18n="read">How to use the scanner</summary><ol><li data-i18n="step1">The scan covers only Pump.fun tokens that completed the bonding curve and migrated to PumpSwap.</li><li data-i18n="step2">The scanner selects the best migrated Pump.fun coins in one Solana ranking.</li><li data-i18n="step3">Press RUN SCAN and wait for the results.</li><li data-i18n="step4">Review liquidity, volume, price change, SENTINEL risk and OVERMIND verdict. Open the DEX link for pool details.</li></ol></details>
<details><summary data-i18n="meaning">What do the labels mean?</summary><p><b>LOW / MEDIUM / HIGH</b> — <span data-i18n="riskmeaning">SENTINEL's heuristic risk bands; higher means more warning signals from the available market data.</span></p><p><b>INTERESTING / WATCH / AVOID</b> — <span data-i18n="verdictmeaning">OVERMIND's rule-based screening labels, not buy/sell signals.</span></p><p><b>Confidence</b> — <span data-i18n="confmeaning">A rough indicator based on available liquidity and volume, not statistical model confidence. No score predicts or guarantees a 10x or 100x return.</span></p></details>
<div class="chainchips"><span class="chainchip">Ethereum</span><span class="chainchip">BNB Chain</span><span class="chainchip">Solana</span></div>
</section>
<p class="note" data-i18n="disclaimer">Important: PHANTOM AI performs heuristic market screening only. It does not audit smart contracts, detect every scam or rug pull, guarantee safety, or provide investment advice. Market data can be delayed, incomplete or unavailable. Token badges are generated from token symbols when the provider does not supply a verified logo image.</p>
</main>
<script>
const T={
en:{tagline:"DEX market intelligence · HUNTER / SENTINEL / OVERMIND",found:"Tokens found",analyzed:"Analyzed",highrisk:"High risk",datasource:"Data source",hunterdesc:"Ranks migrated Pump.fun coins using market momentum, project footprint and narrative signals.",sentineldesc:"Screens liquidity, 24-hour volume and price volatility.",overminddesc:"Combines market signals into a transparent heuristic verdict.",scanner:"Market scanner",scannersub:"Scan migrated Pump.fun coins and rank the strongest opportunities.",run:"RUN SCAN",ready:"Ready. Run a global scan across all supported networks.",results:"Analysis results",noscan:"No scan yet",token:"Rank / token",price:"Price USD",liquidity:"Liquidity",volume:"24h volume",change:"24h change",empty:"No data yet. Run a scan.",guide:"PHANTOM AI — user guide",what:"What is PHANTOM AI?",whatp:"PHANTOM AI is a DEX market-screening dashboard. It collects public pool data from Pump.fun and runs three focused analysis stages. It helps organize market signals; it does not predict prices or guarantee a token is safe.",how:"How does the analysis work?",howhunter:"Fetches two bounded Pump.fun board lists, keeps only completed coins migrated to PumpSwap, removes duplicates and ranks them using available market cap, turnover, trade activity, buy/sell balance, price momentum and token age; when available, it adds project metadata (30%) and narrative cues (15%) to market score (55%).",howsentinel:"Calculates a heuristic risk score from reported liquidity, 24-hour volume, 24-hour price movement and volume relative to liquidity. It labels the result LOW, MEDIUM or HIGH and lists triggered warnings.",howovermind:"Combines liquidity, volume and price-movement thresholds into INTERESTING, WATCH or AVOID, plus a confidence label. This is a rule-based market screen, not an AI smart-contract audit.",read:"How to use the scanner",step1:"The scan covers only Pump.fun tokens that completed the bonding curve and migrated to PumpSwap.",step2:"The scanner selects the best migrated Pump.fun coins in one Solana ranking.",step3:"Press RUN SCAN and wait for the results.",step4:"Review liquidity, volume, price change, SENTINEL risk and OVERMIND verdict. Open the DEX link for pool details.",meaning:"What do the labels mean?",riskmeaning:"SENTINEL's heuristic risk bands; higher means more warning signals from the available market data.",verdictmeaning:"OVERMIND's rule-based screening labels, not buy/sell signals.",confmeaning:"A rough indicator based on available liquidity and volume, not statistical model confidence. No score predicts or guarantees a 10x or 100x return.",disclaimer:"Important: PHANTOM AI performs heuristic market screening only. It does not audit smart contracts, detect every scam or rug pull, guarantee safety, or provide investment advice. Market data can be delayed, incomplete or unavailable. Token badges are generated from token symbols when the provider does not supply a verified logo image.",connecting:"Connecting…",online:"ONLINE",offline:"OFFLINE",scanning:"HUNTER is collecting pools; SENTINEL and OVERMIND are analyzing tokens…",done:"Scan complete",failed:"Scan failed: ",analyzedCount:" analyzed",failedCount:" failed",noResults:"No tokens were analyzed for this network.",open:"Open",error:"Provider error"},
pl:{tagline:"Analityka rynku DEX · HUNTER / SENTINEL / OVERMIND",found:"Znalezione tokeny",analyzed:"Przeanalizowane",highrisk:"Wysokie ryzyko",datasource:"Źródło danych",hunterdesc:"Wybiera 30 najlepszych monet z Ethereum, BNB Chain i Solany w jednym rankingu.",sentineldesc:"Ocenia płynność, wolumen z 24 godzin i zmienność ceny.",overminddesc:"Łączy sygnały rynkowe w przejrzysty werdykt heurystyczny.",scanner:"Skaner rynku",scannersub:"Skanuj Ethereum, BNB Chain i Solanę jednocześnie.",run:"URUCHOM SKAN",ready:"Gotowy. Uruchom wspólny skan wszystkich obsługiwanych sieci.",results:"Wyniki analizy",noscan:"Brak skanu",token:"Ranking / token",price:"Cena USD",liquidity:"Płynność",volume:"Wolumen 24h",change:"Zmiana 24h",empty:"Brak danych. Uruchom skan.",guide:"PHANTOM AI — instrukcja obsługi",what:"Czym jest PHANTOM AI?",whatp:"PHANTOM AI to panel przesiewowej analizy rynku DEX. Pobiera publiczne dane o pulach z Pump.fun i wykonuje trzy etapy analizy. Porządkuje sygnały rynkowe; nie przewiduje cen ani nie gwarantuje bezpieczeństwa tokena.",how:"Jak działa analiza?",howhunter:"Ocenia tokeny po migracji na PumpSwap: 60% wyniku to sygnały rynkowe, a 40% to dostępne informacje o projekcie (opis i linki do strony/społeczności). Brak danych projektu jest oznaczany jako UNKNOWN, nie jest wymyślany.",howsentinel:"Oblicza heurystyczny wynik ryzyka na podstawie zgłoszonej płynności, wolumenu 24h, zmiany ceny 24h oraz relacji wolumenu do płynności. Nadaje poziom LOW, MEDIUM lub HIGH i pokazuje ostrzeżenia.",howovermind:"Łączy progi płynności, wolumenu i zmiany ceny w werdykt INTERESTING, WATCH lub AVOID oraz poziom pewności. To analiza oparta na regułach, a nie audyt smart kontraktu przez AI.",read:"Jak używać skanera",step1:"Skan obejmuje jednocześnie Ethereum, BNB Chain i Solanę.",step2:"Skaner wybiera 30 najlepszych monet ze wszystkich obsługiwanych sieci w jednym rankingu.",step3:"Kliknij URUCHOM SKAN i poczekaj na wyniki.",step4:"Sprawdź płynność, wolumen, zmianę ceny, ryzyko SENTINELA i werdykt OVERMINDA. Link DEX otwiera szczegóły puli.",meaning:"Co oznaczają etykiety?",riskmeaning:"Heurystyczne poziomy ryzyka SENTINELA; wyższy poziom oznacza więcej sygnałów ostrzegawczych w dostępnych danych.",verdictmeaning:"Werdykty przesiewowe OVERMINDA oparte na regułach, a nie sygnały kupna lub sprzedaży.",confmeaning:"Przybliżony wskaźnik oparty na dostępnej płynności i wolumenie, a nie statystyczna pewność modelu. Żaden wynik nie przewiduje ani nie gwarantuje wzrostu 10x czy 100x.",disclaimer:"Ważne: PHANTOM AI wykonuje wyłącznie heurystyczną analizę rynku. Nie audytuje smart kontraktów, nie wykrywa wszystkich oszustw ani rug pulli, nie gwarantuje bezpieczeństwa i nie stanowi porady inwestycyjnej. Dane mogą być opóźnione, niepełne lub niedostępne. Jeśli dostawca nie udostępnia zweryfikowanego logo, identyfikator tokena jest tworzony z jego symbolu.",connecting:"Łączenie…",online:"ONLINE",offline:"OFFLINE",scanning:"HUNTER pobiera pule; SENTINEL i OVERMIND analizują tokeny…",done:"Skan zakończony",failed:"Błąd skanowania: ",analyzedCount:" przeanalizowanych",failedCount:" błędów",noResults:"Nie przeanalizowano tokenów dla tej sieci.",open:"Otwórz",error:"Błąd dostawcy"}
};
let lang="en";const $=id=>document.getElementById(id);
function setLang(l){lang=l;document.documentElement.lang=l;document.querySelectorAll("[data-i18n]").forEach(el=>{let k=el.dataset.i18n;if(T[l][k])el.textContent=T[l][k]});$("en").classList.toggle("active",l==="en");$("pl").classList.toggle("active",l==="pl")}
$("en").onclick=()=>setLang("en");$("pl").onclick=()=>setLang("pl");
const fmt=v=>{if(v===null||v===undefined||v==="")return "—";let n=Number(v);return Number.isFinite(n)?new Intl.NumberFormat("en-US",{maximumFractionDigits:n<1?8:2}).format(n):"—"};
const usd=v=>{let n=Number(v);return Number.isFinite(n)?"$"+fmt(n):"—"};
async function get(path){let r=await fetch(path,{cache:"no-store"});let j=await r.json();if(!r.ok)throw Error(j.detail||j.message||j.error||("HTTP "+r.status));return j}
async function boot(){try{let h=await get("/health");$("health").textContent="● "+T[lang].online+" · v"+h.version;$("health").style.color="#4ade80"}catch(e){$("health").textContent="● "+T[lang].offline;$("health").classList.add("error")}}
function render(data){let list=data.results||[];$("mTokens").textContent=data.hunter?.results_count??"—";$("mAnalyzed").textContent=data.analysis?.analyzed_count??list.filter(x=>!x.market?.is_native_reference).length;$("mHigh").textContent=data.analysis?.sentinel_risk_counts?.HIGH??0;
$("rows").innerHTML=list.map((x,i)=>{let m=x.market||{},s=x.sentinel||{},o=x.overmind||{};let symbol=m.symbol||m.token||((m.token_address||"").slice(0,8)+"…");let link=m.url?`<a href="${m.url}" target="_blank" rel="noopener">${T[lang].open}</a>`:"—";let network=(m.chain||"").toUpperCase()+(m.stage?` · ${m.stage}`:"");return `<tr><td><div class="token"><span class="tokenlogo">${String(i+1).padStart(2,"0")}</span><span><b>${symbol} / USD</b><br><span class="sub">${m.token||symbol} · ${m.token_address||""}</span></span></div></td><td><span class="tag">${network}</span></td><td>${usd(m.price_usd)}</td><td>${usd(m.liquidity_usd)}</td><td>${usd(m.volume_24h_usd)}</td><td>${fmt(Number(m.price_change_24h||0))}%</td><td><span class="tag ${String(m.hunter_category||"").replace(/ /g,"-")}">${m.hunter_category||"—"} · ${m.hunter_score??"—"}</span></td><td><span class="tag ${m.project_data_available?"BREAKOUT":"WATCH"}">${m.project_score==null?"UNKNOWN":m.project_score+"/100"}</span><br><span class="sub">${m.project_data_available?("Narrative "+(m.narrative_score==null?"unknown":m.narrative_score+"/100")+" · "+(m.project_evidence||[]).slice(0,2).join(", ")):"No project metadata"}</span></td><td><span class="tag">${m.horizon||"—"}</span><br><span class="sub">1–2d ${m.horizon_scores?.fast_1_2d??"—"} · 3–7d ${m.horizon_scores?.growth_3_7d??"—"} · LT ${m.horizon_scores?.longer_term??"—"}</span></td><td><span class="tag ${s.risk_level||""}">${s.risk_level||"—"} · ${s.risk_score??"—"}</span></td><td><span class="tag ${o.verdict||""}">${o.verdict||"—"}</span></td><td>${link}</td></tr>`}).join("")||`<tr><td colspan="10">${T[lang].noResults}</td></tr>`;
$("stamp").textContent=new Date(data.timestamp||Date.now()).toLocaleString();let f=data.failures?.length||0;$("status").textContent=`${T[lang].done}: ${list.length}${T[lang].analyzedCount}, ${f}${T[lang].failedCount}.`}
$("run").addEventListener("click",async()=>{let b=$("run");b.disabled=true;$("status").textContent=T[lang].scanning;$("rows").innerHTML='<tr><td colspan="12">…</td></tr>';try{let data=await get(`/api/analyze?limit=20`);render(data)}catch(e){$("status").textContent=T[lang].failed+e.message;$("status").className="status error";$("rows").innerHTML=`<tr><td colspan="10">${T[lang].error}: ${e.message}</td></tr>`}finally{b.disabled=false}});
setLang("en");boot();
</script></body></html>"""

def _now():
    return datetime.now(timezone.utc).isoformat()

def _analyze_pair(pair):
    bt=pair.get("baseToken") or {}
    market={"chain":pair.get("chainId"),"dex":pair.get("dexId"),"pair_address":pair.get("pairAddress"),
      "token":bt.get("name"),"symbol":bt.get("symbol"),"token_address":bt.get("address"),
      "has_image":bt.get("has_image"),"quote_token":(pair.get("quoteToken") or {}).get("symbol"),
      "price_usd":pair.get("priceUsd"),"liquidity_usd":(pair.get("liquidity") or {}).get("usd"),
      "volume_24h_usd":(pair.get("volume") or {}).get("h24"),
      "price_change_24h":(pair.get("priceChange") or {}).get("h24"),
      "url":pair.get("url"),"source":"Pump.fun"}
    return {"market":market,"sentinel":assess_pair(pair),"overmind":analyze_pair(pair)}

async def dispatch(path, query_string=""):
    params=parse_qs(query_string)
    if path in ("/","/dashboard","/app"):
        return HTML,200,"text/html; charset=utf-8"
    if path=="/health":
        return {"status":"healthy","version":VERSION,"timestamp":_now()},200,"application/json; charset=utf-8"
    if path=="/api/agents":
        return {"system":"PHANTOM AI","version":VERSION,"source":"Pump.fun",
                "agents":["HUNTER","SENTINEL","OVERMIND"],"supported_networks":["solana"],"stages":["graduated_pumpswap"]},200,"application/json; charset=utf-8"
    if path=="/api/cache/status":
        return {"version":VERSION,"cache":await kv_diagnostics()},200,"application/json; charset=utf-8"
    if path in ("/api/hunt","/api/analyze"):
        try: limit=int((params.get("limit") or ["20"])[0])
        except ValueError:return {"error":"limit must be an integer"},400,"application/json; charset=utf-8"
        if limit<1 or limit>20:return {"error":"limit must be 20"},400,"application/json; charset=utf-8"
        scan=await scan_latest(limit=limit)
        if path=="/api/hunt":
            return {"system":"PHANTOM AI","agent":"HUNTER","timestamp":_now(),"data":scan},200,"application/json; charset=utf-8"
        if scan.get("status") != "success":
            return {"error":scan.get("message") or "Pump.fun returned no token candidates",
                    "hunter_status":scan.get("status"),"details":scan.get("network_errors",[])},502,"application/json; charset=utf-8"
        tokens=scan.get("tokens") or []; results=[]; failures=[]
        for token in tokens:
            pair={"chainId":token.get("chain"),"baseToken":{"address":token.get("address"),"name":token.get("name"),"symbol":token.get("symbol")},
              "quoteToken":{"symbol":"USD"},"priceUsd":token.get("price_usd"),
              "liquidity":{"usd":token.get("liquidity_usd")},"volume":{"h24":token.get("volume_24h_usd")},
              "priceChange":{"h24":token.get("price_change_24h")}}
            item={"market":{"chain":token.get("chain"),"stage":token.get("stage"),"bonding_curve_progress":token.get("bonding_curve_progress"),"dex":"Pump.fun launch market","pair_address":None,
              "token":token.get("name"),"symbol":token.get("symbol"),"token_address":token.get("address"),
              "quote_token":"USD","price_usd":token.get("price_usd"),"liquidity_usd":token.get("liquidity_usd"),
              "volume_24h_usd":token.get("volume_24h_usd"),"price_change_24h":token.get("price_change_24h"),
              "txns_24h":token.get("txns_24h"),"fdv_usd":token.get("fdv_usd"),"url":token.get("url"),
              "hunter_score":token.get("hunter_score"),"hunter_category":token.get("hunter_category"),
              "market_score":token.get("market_score"),"project_score":token.get("project_score"),"narrative_score":token.get("narrative_score"),
              "project_data_available":token.get("project_data_available"),"project_evidence":token.get("project_evidence",[]),
              "project_description":token.get("project_description"),"website":token.get("website"),
              "twitter":token.get("twitter"),"telegram":token.get("telegram"),"github":token.get("github"),
              "horizon":token.get("horizon"),"horizon_scores":token.get("horizon_scores"),
              "reference_example":token.get("reference_example"),"reference_comparison":token.get("reference_comparison"),
              "source":"Pump.fun"},"sentinel":assess_pair(pair),"overmind":analyze_pair(pair)}
            results.append(item)
        risks={};verdicts={}
        for item in results:
            k=item["sentinel"]["risk_level"];risks[k]=risks.get(k,0)+1
            k=item["overmind"]["verdict"];verdicts[k]=verdicts.get(k,0)+1
        return {"system":"PHANTOM AI","version":VERSION,"source":"Pump.fun","timestamp":_now(),
          "hunter":{"status":scan.get("status"),"results_count":len(tokens),"provider_request_count":scan.get("provider_request_count"),
            "unique_candidates":scan.get("unique_candidates")},
          "analysis":{"requested":len(tokens),"analyzed_count":len(results),"failed_count":len(failures),
            "sentinel_risk_counts":risks,"overmind_verdict_counts":verdicts},
          "results":results,"failures":failures,
          "notice":"Global heuristic ranking only; not a prediction or investment advice."},200,"application/json; charset=utf-8"
    if path.startswith("/api/token/"):
        addr=path[len("/api/token/"):];raw=(params.get("chain_id") or ["eth"])[0].lower()
        if raw not in ALLOWED:return {"error":"Unsupported network. Use eth, bsc or sol."},400,"application/json; charset=utf-8"
        try:pairs=await get_token_pairs(addr,ALLOWED[raw])
        except Exception as exc:return {"error":str(exc)[:220]},502,"application/json; charset=utf-8"
        return {"system":"PHANTOM AI","source":"Pump.fun","results_count":len(pairs),
                "results":[_analyze_pair(p) for p in pairs[:10]]},200,"application/json; charset=utf-8"
    return {"error":"Not found"},404,"application/json; charset=utf-8"
