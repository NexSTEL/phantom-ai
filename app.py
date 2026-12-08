"""PHANTOM AI 0.4.2 full dashboard and API."""
from datetime import datetime, timezone
from urllib.parse import parse_qs
from hunter import get_token_pairs, scan_latest, kv_diagnostics
from sentinel import assess_pair
from overmind import analyze_pair

VERSION = "0.4.2"

HTML = r"""<!doctype html>
<html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#090d18"><title>PHANTOM AI</title>
<style>
:root{color-scheme:dark;--bg:#090d18;--panel:#111a2b;--line:#25334c;--muted:#91a1bb;--text:#edf3ff;--cyan:#51d5e8;--green:#4ade80;--amber:#fbbf24;--red:#fb7185}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 20% 0%,#172746 0,transparent 45%),var(--bg);color:var(--text);font:15px system-ui,-apple-system,Segoe UI,sans-serif}
.wrap{max-width:1180px;margin:auto;padding:22px}.top{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}
.brand{font-size:25px;font-weight:850;letter-spacing:2px}.brand span{color:var(--cyan)}.sub{color:var(--muted);font-size:13px;margin-top:3px}
.pill{border:1px solid var(--line);border-radius:999px;padding:8px 12px;color:var(--muted);font-size:12px}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:22px 0}.card,.panel{background:linear-gradient(145deg,#131e32,#0e1727);border:1px solid var(--line);border-radius:16px;padding:17px}
.metric{font-size:27px;font-weight:800;margin-top:7px}.label{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:1px}
.controls{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:15px 0}
button,select{background:#17243a;border:1px solid #344763;color:var(--text);padding:11px 15px;border-radius:10px;font-weight:650}
button.primary{background:linear-gradient(90deg,#087e9a,#176c9c);border:0}button:disabled{opacity:.5}
.status{color:var(--muted);font-size:13px}.agents{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:12px 0 20px}
.agent{border:1px solid var(--line);background:#101a2b;border-radius:13px;padding:14px}.agent b{display:block;margin-bottom:5px}.agent small{color:var(--muted)}
.tablewrap{overflow:auto}table{width:100%;border-collapse:collapse;min-width:760px}th,td{text-align:left;padding:12px 10px;border-bottom:1px solid var(--line);font-size:13px}th{color:var(--muted);font-weight:600}
.tag{display:inline-block;padding:4px 8px;border-radius:99px;background:#1e3048;font-size:11px}.LOW,.INTERESTING{color:var(--green)}.MEDIUM,.WATCH{color:var(--amber)}.HIGH,.AVOID{color:var(--red)}
.note{color:var(--muted);font-size:12px;line-height:1.55;margin-top:18px}.error{color:var(--red)}a{color:var(--cyan)}
@media(max-width:760px){.wrap{padding:15px}.grid{grid-template-columns:repeat(2,1fr)}.agents{grid-template-columns:1fr}.brand{font-size:21px}}
</style></head><body><main class="wrap">
<header class="top"><div><div class="brand">PHANTOM <span>AI</span></div><div class="sub">Autonomiczny skaner rynku DEX · HUNTER / SENTINEL / OVERMIND</div></div><div class="pill" id="health">Łączenie z Workerem…</div></header>
<section class="grid">
<div class="card"><div class="label">Tokeny znalezione</div><div class="metric" id="mTokens">—</div></div>
<div class="card"><div class="label">Przeanalizowane</div><div class="metric" id="mAnalyzed">—</div></div>
<div class="card"><div class="label">Wysokie ryzyko</div><div class="metric" id="mHigh">—</div></div>
<div class="card"><div class="label">Źródło danych</div><div class="metric" style="font-size:20px">DexPaprika</div></div>
</section>
<section class="agents">
<div class="agent"><b>⌕ HUNTER</b><small>Wyszukuje nowe pule i maksymalnie 30 unikalnych tokenów.</small></div>
<div class="agent"><b>◈ SENTINEL</b><small>Ocenia płynność, wolumen i zmienność rynku.</small></div>
<div class="agent"><b>✧ OVERMIND</b><small>Łączy wskaźniki i tworzy heurystyczny werdykt.</small></div>
</section>
<section class="panel">
<div class="top"><div><b>Panel skanowania</b><div class="sub">Jedno kliknięcie uruchamia pobranie danych i analizę listy.</div></div>
<div class="controls"><select id="chain"><option value="eth">Ethereum</option><option value="bsc">BNB Chain</option><option value="base">Base</option><option value="sol">Solana</option><option value="arbitrum">Arbitrum</option><option value="polygon">Polygon</option></select>
<select id="limit"><option>30</option><option>20</option><option>10</option></select>
<button class="primary" id="run">URUCHOM SKAN</button></div></div>
<div class="status" id="status">Gotowy. Wybierz sieć i uruchom skan.</div>
</section>
<section class="panel" style="margin-top:14px"><div class="top"><b>Wyniki analizy</b><span class="pill" id="stamp">Brak skanu</span></div>
<div class="tablewrap"><table><thead><tr><th>Token</th><th>Cena USD</th><th>Płynność</th><th>Wolumen 24h</th><th>Zmiana 24h</th><th>SENTINEL</th><th>OVERMIND</th><th>DEX</th></tr></thead><tbody id="rows"><tr><td colspan="8" class="status">Brak danych. Uruchom skan.</td></tr></tbody></table></div></section>
<p class="note">Uwaga: PHANTOM AI wykonuje heurystyczne przesiewanie danych rynkowych. Nie przeprowadza audytu smart kontraktów, nie gwarantuje bezpieczeństwa i nie stanowi rekomendacji kupna ani sprzedaży. Dane zależą od dostępności i jakości DexPaprika. Sekret API pozostaje po stronie Cloudflare i nie jest wysyłany do przeglądarki.</p>
</main>
<script>
const $=id=>document.getElementById(id);
const fmt=(v)=>{if(v===null||v===undefined||v==="")return "—";let n=Number(v);return Number.isFinite(n)?new Intl.NumberFormat("en-US",{maximumFractionDigits:n<1?8:2}).format(n):"—"};
const usd=v=>{let n=Number(v);return Number.isFinite(n)?"$"+fmt(n):"—"};
async function get(path){let r=await fetch(path,{cache:"no-store"});let j=await r.json();if(!r.ok)throw Error(j.detail||j.message||j.error||("HTTP "+r.status));return j}
async function boot(){try{let h=await get("/health");$("health").textContent="● ONLINE · v"+h.version;$("health").style.color="#4ade80"}catch(e){$("health").textContent="● OFFLINE";$("health").classList.add("error")}}
function render(data){let list=data.results||[];$("mTokens").textContent=data.hunter?.results_count??"—";$("mAnalyzed").textContent=data.analysis?.analyzed_count??list.length;$("mHigh").textContent=data.analysis?.sentinel_risk_counts?.HIGH??0;
$("rows").innerHTML=list.map(x=>{let m=x.market||{},s=x.sentinel||{},o=x.overmind||{};let symbol=m.symbol||m.token||((m.token_address||"").slice(0,10)+"…");let link=m.url?`<a href="${m.url}" target="_blank" rel="noopener">Otwórz</a>`:"—";return `<tr><td><b>${symbol}</b><br><span class="sub">${m.token_address||""}</span></td><td>${usd(m.price_usd)}</td><td>${usd(m.liquidity_usd)}</td><td>${usd(m.volume_24h_usd)}</td><td>${fmt(Number(m.price_change_24h||0)*100)}%</td><td><span class="tag ${s.risk_level||""}">${s.risk_level||"—"} · ${s.risk_score??"—"}</span></td><td><span class="tag ${o.verdict||""}">${o.verdict||"—"}</span></td><td>${link}</td></tr>`}).join("")||`<tr><td colspan="8">Brak przeanalizowanych tokenów.</td></tr>`;
$("stamp").textContent=new Date(data.timestamp||Date.now()).toLocaleString();let f=data.failures?.length||0;$("status").textContent=`Skan zakończony: ${list.length} przeanalizowanych, ${f} błędów. HUNTER znalazł ${data.hunter?.results_count??0}.`;
}
$("run").addEventListener("click",async()=>{let b=$("run");b.disabled=true;$("status").textContent="HUNTER pobiera dane, SENTINEL i OVERMIND analizują tokeny…";$("rows").innerHTML='<tr><td colspan="8">Trwa analiza…</td></tr>';try{let chain=$("chain").value,limit=$("limit").value;let data=await get(`/api/analyze?limit=${limit}&chain_id=${encodeURIComponent(chain)}`);render(data)}catch(e){$("status").textContent="Błąd: "+e.message;$("status").className="status error";$("rows").innerHTML='<tr><td colspan="8">Nie udało się wykonać skanu. Sprawdź status i spróbuj później.</td></tr>'}finally{b.disabled=false}});
boot();
</script></body></html>"""

def _now():
    return datetime.now(timezone.utc).isoformat()

def _analyze_pair(pair):
    market = {
        "chain": pair.get("chainId"), "dex": pair.get("dexId"),
        "pair_address": pair.get("pairAddress"),
        "token": (pair.get("baseToken") or {}).get("name"),
        "symbol": (pair.get("baseToken") or {}).get("symbol"),
        "token_address": (pair.get("baseToken") or {}).get("address"),
        "quote_token": (pair.get("quoteToken") or {}).get("symbol"),
        "price_usd": pair.get("priceUsd"),
        "liquidity_usd": (pair.get("liquidity") or {}).get("usd"),
        "volume_24h_usd": (pair.get("volume") or {}).get("h24"),
        "price_change_24h": pair.get("priceChange", {}).get("h24"),
        "url": pair.get("url"), "source": "DexPaprika"
    }
    return {"market":market,"sentinel":assess_pair(pair),"overmind":analyze_pair(pair)}

async def dispatch(path, query_string=""):
    params=parse_qs(query_string)
    if path in ("/","/dashboard","/app"):
        return HTML,200,"text/html; charset=utf-8"
    if path=="/health":
        return {"status":"healthy","version":VERSION,"timestamp":_now()},200,"application/json; charset=utf-8"
    if path=="/api/agents":
        return {"system":"PHANTOM AI","version":VERSION,"source":"DexPaprika",
                "agents":["HUNTER","SENTINEL","OVERMIND"]},200,"application/json; charset=utf-8"
    if path=="/api/cache/status":
        return {"version":VERSION,"cache":await kv_diagnostics()},200,"application/json; charset=utf-8"
    if path=="/api/hunt":
        try: limit=int((params.get("limit") or ["30"])[0])
        except ValueError: return {"error":"limit must be an integer"},400,"application/json; charset=utf-8"
        chain=(params.get("chain_id") or [None])[0]
        data=await scan_latest(chain_id=chain,limit=max(1,min(30,limit)))
        return {"system":"PHANTOM AI","agent":"HUNTER","timestamp":_now(),"data":data},200,"application/json; charset=utf-8"
    if path=="/api/analyze":
        try: limit=int((params.get("limit") or ["30"])[0])
        except ValueError: return {"error":"limit must be an integer"},400,"application/json; charset=utf-8"
        if limit<1 or limit>30:return {"error":"limit must be 1..30"},400,"application/json; charset=utf-8"
        chain=(params.get("chain_id") or [None])[0]
        scan=await scan_latest(chain_id=chain,limit=limit)
        tokens=scan.get("tokens") or []
        results=[];failures=[]
        for t in tokens:
            addr=t.get("address")
            try:
                pairs=await get_token_pairs(addr,chain or t.get("chain") or "eth")
                if not pairs:
                    failures.append({"address":addr,"symbol":t.get("symbol"),"error":"No cached pool data"});continue
                pair=pairs[0]
                result=_analyze_pair(pair)
                result["market"]["token_address"]=addr
                result["market"]["symbol"]=result["market"].get("symbol") or t.get("symbol")
                result["market"]["token"]=result["market"].get("token") or t.get("name")
                results.append(result)
            except Exception as exc:
                failures.append({"address":addr,"symbol":t.get("symbol"),"error":str(exc)[:160]})
        risks={};verdicts={}
        for r in results:
            k=r["sentinel"]["risk_level"];risks[k]=risks.get(k,0)+1
            k=r["overmind"]["verdict"];verdicts[k]=verdicts.get(k,0)+1
        return {"system":"PHANTOM AI","version":VERSION,"source":"DexPaprika","timestamp":_now(),
          "hunter":{"status":scan.get("status"),"results_count":len(tokens),"provider_request_count":scan.get("provider_request_count")},
          "analysis":{"requested":len(tokens),"analyzed_count":len(results),"failed_count":len(failures),
             "sentinel_risk_counts":risks,"overmind_verdict_counts":verdicts},
          "results":results,"failures":failures,
          "notice":"Heuristic market screening only; not a smart-contract audit or investment advice."},200,"application/json; charset=utf-8"
    if path.startswith("/api/token/"):
        addr=path[len("/api/token/"):]
        chain=(params.get("chain_id") or [None])[0]
        try:pairs=await get_token_pairs(addr,chain)
        except Exception as exc:return {"error":str(exc)[:250]},502,"application/json; charset=utf-8"
        if not pairs:return {"error":"No pools found"},404,"application/json; charset=utf-8"
        return {"system":"PHANTOM AI","source":"DexPaprika","results_count":len(pairs),
                "results":[_analyze_pair(p) for p in pairs[:10]]},200,"application/json; charset=utf-8"
    return {"error":"Not found"},404,"application/json; charset=utf-8"
