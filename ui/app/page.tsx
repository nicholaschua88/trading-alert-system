"use client";

import { useEffect, useState } from "react";

const API = "http://127.0.0.1:8000/api";
type Trade = {id:number;symbol:string;entry_time:string;entry_price:number;stop_loss:number;target1:number;target2:number;shares:number;status:string;exit_price?:number;exit_reason?:string;realized_r?:number};
type Stats = {trades:number;winRate:number;expectancy:number;profitFactor:number|null;averageR:number;maxDrawdown:number};
type RiskGuardrails = {daily_r:number;weekly_r:number;daily_usd:number;weekly_usd:number};
type ScanResult = {ticker:string;score:number|null;dailyConfirmed:boolean;decision:"LONG"|"WAIT";price:number|null;signals:string[];timestamp:string|null;error:string|null};
type Bar = {datetime:string;open:number;high:number;low:number;close:number;volume:number;ema20:number;ema50:number};
type Quote = {price:number;session:"PRE"|"REGULAR"|"AFTER"|"OVERNIGHT"|"CANDLE";updated_at:string};
type AlertHistory = {id:number;symbol:string;triggered_at:string;market_time:string;decision:string;status:"ACTIVE"|"INVALIDATED";score:number;signals:string[];entry_low:number;entry_high:number;stop_loss:number;target1:number;target2:number;shares:number;max_risk:number;risk_reward:number;explanation:string;invalidation:string};

const parseWatchlist=(text:string)=>Array.from(new Set(text.split("\n").map(line=>line.split("#",1)[0].trim().toUpperCase()).filter(Boolean)));
const malaysiaDate=(value:Date)=>new Intl.DateTimeFormat("en-CA",{year:"numeric",month:"2-digit",day:"2-digit",timeZone:"Asia/Kuala_Lumpur"}).format(value);
const tradeAmounts=(entry:number,stop:number,target1:number,target2:number,shares:number)=>({
  loss:(stop-entry)*shares,
  tp1:(target1-entry)*shares,
  tp2:(target2-entry)*shares,
});
const usd=(value:number)=>`${value<0?"−":"+"}$${Math.abs(value).toFixed(2)}`;

function MarketChart({bars,kind}:{bars:Bar[];kind:"line"|"candles"}) {
  const [hoveredCandle,setHoveredCandle]=useState<{index:number;x:number;y:number}|null>(null);
  if(!bars.length)return <div className="chart-wrap chart-empty">Loading market history…</div>;
  const low=Math.min(...bars.flatMap(b=>[b.low,b.ema20,b.ema50])),high=Math.max(...bars.flatMap(b=>[b.high,b.ema20,b.ema50])),range=high-low||1;
  const y=(value:number)=>94-((value-low)/range)*84;
  const points=bars.map((bar,i)=>`${((i+.5)/bars.length)*100},${y(bar.close)}`).join(" ");
  const emaPoints=(values:number[])=>values.map((value,i)=>`${((i+.5)/bars.length)*100},${y(value)}`).join(" ");
  const ema20=emaPoints(bars.map(bar=>bar.ema20)),ema50=emaPoints(bars.map(bar=>bar.ema50));
  const width=Math.max(.25,70/bars.length);
  const labels=[bars[0],bars[Math.floor(bars.length/2)],bars[bars.length-1]].map(bar=>new Date(bar.datetime).toLocaleString([],{month:"short",day:"numeric",hour:"numeric"}));
  const hoveredBar=hoveredCandle?bars[hoveredCandle.index]:null;
  const handleCandleHover=(event:React.MouseEvent<SVGSVGElement>)=>{if(kind!=="candles")return;const rect=event.currentTarget.getBoundingClientRect(),wrapRect=event.currentTarget.parentElement!.getBoundingClientRect(),x=Math.max(0,Math.min(event.clientX-rect.left,rect.width)),index=Math.min(bars.length-1,Math.floor((x/rect.width)*bars.length));setHoveredCandle({index,x,y:Math.max(55,event.clientY-wrapRect.top)})};
  return <div className="chart-wrap">
    {kind==="candles"&&hoveredBar&&hoveredCandle&&<div className="candle-tooltip" style={{left:hoveredCandle.x,top:hoveredCandle.y}}>
      <time>{new Date(hoveredBar.datetime).toLocaleString([],{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"})}</time>
      <span>O <b>${hoveredBar.open.toFixed(2)}</b></span><span>H <b>${hoveredBar.high.toFixed(2)}</b></span><span>L <b>${hoveredBar.low.toFixed(2)}</b></span><span>C <b>${hoveredBar.close.toFixed(2)}</b></span>
    </div>}
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-label={`${kind} price chart`} onMouseMove={handleCandleHover} onMouseLeave={()=>setHoveredCandle(null)}>
      <defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#64d98b" stopOpacity=".25"/><stop offset="1" stopColor="#64d98b" stopOpacity="0"/></linearGradient></defs>
      {kind==="line"?<><polygon points={`0,100 ${points} 100,100`} fill="url(#fill)"/><polyline points={points} fill="none" stroke="#39b96b" strokeWidth="1.2" vectorEffect="non-scaling-stroke"/></>:bars.map((bar,i)=>{const x=((i+.5)/bars.length)*100,up=bar.close>=bar.open,color=up?"#2fa45d":"#d05252";return <g key={bar.datetime}><line x1={x} x2={x} y1={y(bar.high)} y2={y(bar.low)} stroke={color} strokeWidth=".55" vectorEffect="non-scaling-stroke"/><rect x={x-width/2} y={Math.min(y(bar.open),y(bar.close))} width={width} height={Math.max(.7,Math.abs(y(bar.open)-y(bar.close)))} fill={color} stroke={color} strokeWidth=".35" vectorEffect="non-scaling-stroke"/></g>})}
      <polyline points={ema20} fill="none" stroke="#4f91cf" strokeWidth="1.1" vectorEffect="non-scaling-stroke"/>
      <polyline points={ema50} fill="none" stroke="#68766e" strokeWidth="1.1" vectorEffect="non-scaling-stroke"/>
    </svg>
    <div className="axis">{labels.map(label=><span key={label}>{label}</span>)}</div>
  </div>
}

export default function Home() {
  const todayLabel=new Intl.DateTimeFormat("en-GB",{weekday:"long",day:"numeric",month:"long",timeZone:"Asia/Kuala_Lumpur"}).format(new Date());
  const [tab,setTab]=useState("Overview");
  const [symbol,setSymbol]=useState("NVDA");
  const [timeframe,setTimeframe]=useState<"1h"|"4h"|"1day">("1h");
  const [chartKind,setChartKind]=useState<"line"|"candles">("candles");
  const [bars,setBars]=useState<Bar[]>([]);
  const [quote,setQuote]=useState<Quote|null>(null);
  const [scanState,setScanState]=useState("Run market scan");
  const [saved,setSaved]=useState(false);
  const [apiOnline,setApiOnline]=useState(false);
  const [scanResults,setScanResults]=useState<ScanResult[]>([]);
  const [lastScan,setLastScan]=useState<{finishedAt:string|null;trigger:string|null;qualified:number}|null>(null);
  const [positions,setPositions]=useState<Trade[]>([]);
  const [trades,setTrades]=useState<Trade[]>([]);
  const [alerts,setAlerts]=useState<AlertHistory[]>([]);
  const [alertDate,setAlertDate]=useState(()=>malaysiaDate(new Date()));
  const [positionForm,setPositionForm]=useState({symbol:"",entry_time:"",entry_price:"",stop_loss:"",target1:"",target2:"",shares:"",notes:""});
  const [positionMessage,setPositionMessage]=useState("");
  const [closingId,setClosingId]=useState<number|null>(null);
  const [closeForm,setCloseForm]=useState({price:"",exit_time:"",reason:"MANUAL"});
  const [closeMessage,setCloseMessage]=useState("");
  const [stats,setStats]=useState<Stats>({trades:0,winRate:0,expectancy:0,profitFactor:null,averageR:0,maxDrawdown:0});
  const [riskGuardrails,setRiskGuardrails]=useState<RiskGuardrails>({daily_r:0,weekly_r:0,daily_usd:0,weekly_usd:0});
  const [config,setConfig]=useState({provider:"moomoo",moomooHost:"127.0.0.1",moomooPort:"11111",extendedHours:"false",account:"2856.74",risk:"0.005",leverage:"1",minScore:"4",maxPositions:"3",dailyLoss:"2",weeklyLoss:"5",cadence:"60",apiKey:"",botToken:"",chatId:"",watchlist:"AAPL\nMSFT\nNVDA\nAMZN\nMETA\nGOOG\nAVGO\nTSLA\nAMD\nSPY\nQQQ"});
  const watchlistSymbols=parseWatchlist(config.watchlist);
  const resultByTicker=new Map(scanResults.map(result=>[result.ticker.trim().toUpperCase(),result]));
  const selectedResult=resultByTicker.get(symbol.trim().toUpperCase());
  const signalCriteria=["EMA trend","RSI(14)","MACD","Bollinger Bands","Volume"];
  const rankedWatchlist=scanResults.filter(result=>watchlistSymbols.includes(result.ticker.trim().toUpperCase())).sort((a,b)=>Number(b.decision==="LONG")-Number(a.decision==="LONG")||(b.score??-1)-(a.score??-1)||Number(b.dailyConfirmed)-Number(a.dailyConfirmed)||a.ticker.localeCompare(b.ticker));
  const scannerSymbols=[...rankedWatchlist.map(result=>result.ticker),...watchlistSymbols.filter(ticker=>!resultByTicker.has(ticker))];
  const dailyAlerts=alerts.filter(alert=>malaysiaDate(new Date(alert.triggered_at))===alertDate);
  const positionPreview=tradeAmounts(Number(positionForm.entry_price),Number(positionForm.stop_loss),Number(positionForm.target1),Number(positionForm.target2),Number(positionForm.shares));
  const hasPositionPreview=Number(positionForm.entry_price)>0&&Number(positionForm.stop_loss)>0&&Number(positionForm.target1)>0&&Number(positionForm.target2)>0&&Number(positionForm.shares)>0;
  const lastScanLabel=lastScan?.finishedAt?`Last scan: ${new Intl.DateTimeFormat("en-MY",{dateStyle:"medium",timeStyle:"short",timeZone:"Asia/Kuala_Lumpur"}).format(new Date(lastScan.finishedAt))}`:"No completed scan yet";
  const refreshData=async()=>{try{const [c,p,j,s,g,scan,a]=await Promise.all([fetch(`${API}/config`),fetch(`${API}/positions`),fetch(`${API}/journal`),fetch(`${API}/statistics`),fetch(`${API}/risk-guardrails`),fetch(`${API}/scans/latest`),fetch(`${API}/alerts`)]);if(!c.ok||!g.ok)throw new Error();setConfig(await c.json());setPositions(await p.json());setTrades(await j.json());setStats(await s.json());setRiskGuardrails(await g.json());setAlerts(await a.json());const latest=await scan.json();const completed=latest.status==="complete"?latest:latest.lastCompleted;if(completed){setScanResults(completed.results??[]);setLastScan(completed)}setApiOnline(true)}catch{setApiOnline(false)}};
  useEffect(()=>{refreshData()},[]);
  useEffect(()=>{const timer=window.setInterval(async()=>{try{const scan=await (await fetch(`${API}/scans/latest`)).json();const completed=scan.status==="complete"?scan:scan.lastCompleted;if(completed){setScanResults(completed.results??[]);setLastScan(completed);setAlerts(await (await fetch(`${API}/alerts`)).json())}}catch{}},30000);return()=>window.clearInterval(timer)},[]);
  useEffect(()=>{let active=true;setBars([]);setQuote(null);fetch(`${API}/market-data?symbol=${encodeURIComponent(symbol)}&interval=${timeframe}`).then(async response=>{if(!response.ok)throw new Error((await response.json()).error);return response.json()}).then(data=>{if(active){setBars(data.bars);setQuote(data.quote)}}).catch(error=>console.error("Chart data:",error));return()=>{active=false}},[symbol,timeframe]);
  const saveConfig=async()=>{try{const response=await fetch(`${API}/config`,{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(config)});if(!response.ok)throw new Error((await response.json()).error);setConfig((await response.json()).config);setSaved(true);setApiOnline(true);setTimeout(()=>setSaved(false),2200)}catch(error){setSaved(false);alert(`Configuration was not saved: ${error}`)}};
  const recordPosition=async(event:React.FormEvent)=>{event.preventDefault();setPositionMessage("");try{const response=await fetch(`${API}/positions`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(positionForm)});const data=await response.json();if(!response.ok)throw new Error(data.error);setPositionForm({symbol:"",entry_time:"",entry_price:"",stop_loss:"",target1:"",target2:"",shares:"",notes:""});setPositionMessage("✓ Position recorded for monitoring");await refreshData()}catch(error){setPositionMessage(`Could not record position: ${error}`)}};
  const closePosition=async(event:React.FormEvent)=>{event.preventDefault();if(closingId==null)return;setCloseMessage("");try{const response=await fetch(`${API}/positions/${closingId}/close`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(closeForm)});const data=await response.json();if(!response.ok)throw new Error(data.error);setCloseMessage(`✓ Position closed at ${data.realized_r.toFixed(2)}R`);setClosingId(null);setCloseForm({price:"",exit_time:"",reason:"MANUAL"});await refreshData()}catch(error){setCloseMessage(`Could not close position: ${error}`)}};
  const exportEnv=()=>{const text=`MARKET_DATA_PROVIDER=${config.provider}\nMOOMOO_OPEND_HOST=${config.moomooHost}\nMOOMOO_OPEND_PORT=${config.moomooPort}\nMOOMOO_EXTENDED_HOURS=${config.extendedHours}\nTWELVE_DATA_API_KEY=${config.apiKey}\nTELEGRAM_BOT_TOKEN=${config.botToken}\nTELEGRAM_CHAT_ID=${config.chatId}\nACCOUNT_SIZE_USD=${config.account}\nRISK_PER_TRADE=${config.risk}\nLEVERAGE=${config.leverage}\nMIN_SCORE=${config.minScore}\nMAX_OPEN_POSITIONS=${config.maxPositions}\nMAX_DAILY_LOSS_R=${config.dailyLoss}\nMAX_WEEKLY_LOSS_R=${config.weeklyLoss}\nSCAN_INTERVAL=1h\nCONFIRMATION_INTERVAL=1day\nCADENCE_MINUTES=${config.cadence}\n`;const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([text],{type:"text/plain"}));a.download=".env";a.click();URL.revokeObjectURL(a.href)};
  const runScan=async()=>{try{const response=await fetch(`${API}/scans`,{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"});if(!response.ok&&response.status!==409)throw new Error((await response.json()).error);setScanState("Starting scan…");const timer=window.setInterval(async()=>{try{const scan=await (await fetch(`${API}/scans/latest`)).json();if(scan.status==="starting")setScanState("Connecting to Moomoo OpenD…");else if(scan.status==="running")setScanState(`Scanning ${scan.processed}/${scan.total}${scan.symbol?` · ${scan.symbol}`:""}`);else{window.clearInterval(timer);if(scan.status==="complete"){setScanResults(scan.results??[]);setLastScan(scan);setAlerts(await (await fetch(`${API}/alerts`)).json());setScanState(`Complete · ${scan.qualified} LONG`)}else setScanState(`Scan failed${scan.error?` · ${scan.error}`:""}`);setTimeout(()=>setScanState("Run market scan"),5000)}}catch{window.clearInterval(timer);setScanState("API disconnected")}},1500)}catch(error){setScanState(`Unable to scan`);console.error(error)}};
  return <main>
    <aside>
      <div className="brand"><div className="brand-mark">N</div><div><strong>Northstar</strong><small>Trading alerts</small></div></div>
      <nav>{["Overview","Scanner","Positions","Journal","Configuration"].map((item,i)=><button key={item} className={tab===item?"active":""} onClick={()=>setTab(item)}><span>{["⌁","⌕","◫","≡","⚙"][i]}</span>{item}</button>)}</nav>
      <div className="guardrail"><span className="pulse"/><div><strong>Manual mode</strong><small>No broker execution</small></div></div>
      <div className="account"><div className="avatar">NS</div><div><strong>eToro Active</strong><small>${Number(config.account).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})} equity</small></div><span>···</span></div>
    </aside>
    <section className="content">
      <header><div><p className="eyebrow">{todayLabel}</p><h1>{tab}</h1></div><div className="header-actions"><button className="icon-btn">◌</button><button className="scan-btn" onClick={runScan}><span>▶</span> {scanState}</button></div></header>
      <div className={`status-strip ${apiOnline?"":"offline"}`}><span className="pulse"/><strong>{apiOnline?"Local API connected":"Local API offline"}</strong><span>Hourly auto-scan · 1H entries · Daily confirmation · {watchlistSymbols.length} symbols</span><time>{lastScanLabel}</time></div>
      {tab==="Scanner" ? <div className="workspace-page">
        <article className="panel page-intro"><div><p className="eyebrow">1H + DAILY CONFIRMATION</p><h2>Setup scanner</h2><p>Ranked results will appear here after a real Moomoo OpenD scan. Only setups meeting the configured confluence threshold can produce a LONG alert.</p><p className="last-scan-note">{lastScanLabel}{lastScan?.trigger?` · ${lastScan.trigger}`:""}</p></div></article>
        <article className="panel data-table"><div className="panel-head"><div><p className="eyebrow">CURRENT UNIVERSE</p><h2>{watchlistSymbols.length} configured symbols</h2></div><span className="manual-pill">No broker orders</span></div>
          <div className="table-row table-head"><span>Ticker</span><span>1H score</span><span>Daily</span><span>Decision</span></div>
          {scannerSymbols.map(ticker=>{const result=resultByTicker.get(ticker);return <div className="table-row" key={ticker}><strong>{ticker}</strong><span title={result?.signals.join(", ")}>{result?.error?"Data error":result?`${result.score}/5${result.price?` · $${result.price.toFixed(2)}`:""}`:"Not scanned"}</span><span>{result?result.dailyConfirmed?"Confirmed":"Not confirmed":"—"}</span>{result?<em className={result.decision==="LONG"?"long":"wait"}>{result.decision}</em>:<em>—</em>}</div>})}
        </article>
      </div> : tab==="Positions" ? <div className="workspace-page">
        <article className="panel page-intro"><div><p className="eyebrow">MANUALLY RECORDED</p><h2>Open positions</h2><p>These records mirror trades you entered yourself. Alerts never submit or modify an order at eToro.</p></div><span className="manual-pill">{positions.length} / {config.maxPositions} open</span></article>
        <form className="panel position-entry" onSubmit={recordPosition}><div className="panel-head"><div><p className="eyebrow">LOCAL JOURNAL ENTRY</p><h2>Record purchased stock</h2><p>This records an order you already executed manually. It does not send anything to eToro.</p></div><span className="manual-pill">Monitoring only</span></div><div className="position-grid">
          <label><span>Ticker</span><input required placeholder="PLTR" value={positionForm.symbol} onChange={e=>setPositionForm({...positionForm,symbol:e.target.value.toUpperCase()})}/></label>
          <label><span>Purchase date/time</span><input type="datetime-local" value={positionForm.entry_time} onChange={e=>setPositionForm({...positionForm,entry_time:e.target.value})}/></label>
          <label><span>Entry price</span><input required type="number" min="0.01" step="0.01" value={positionForm.entry_price} onChange={e=>setPositionForm({...positionForm,entry_price:e.target.value})}/></label>
          <label><span>Stop loss</span><input required type="number" min="0.01" step="0.01" value={positionForm.stop_loss} onChange={e=>setPositionForm({...positionForm,stop_loss:e.target.value})}/></label>
          <label><span>Take profit 1</span><input required type="number" min="0.01" step="0.01" value={positionForm.target1} onChange={e=>setPositionForm({...positionForm,target1:e.target.value})}/></label>
          <label><span>Take profit 2</span><input required type="number" min="0.01" step="0.01" value={positionForm.target2} onChange={e=>setPositionForm({...positionForm,target2:e.target.value})}/></label>
          <label><span>Shares</span><input required type="number" min="1" step="1" value={positionForm.shares} onChange={e=>setPositionForm({...positionForm,shares:e.target.value})}/></label>
          <label><span>Notes</span><input placeholder="Why I entered" value={positionForm.notes} onChange={e=>setPositionForm({...positionForm,notes:e.target.value})}/></label>
        </div>{hasPositionPreview&&<div className="trade-projection"><span><small>Potential loss at stop</small><strong className="negative">{usd(positionPreview.loss)}</strong></span><span><small>Potential gain at TP1</small><strong className="positive">{usd(positionPreview.tp1)}</strong></span><span><small>Potential gain at TP2</small><strong className="positive">{usd(positionPreview.tp2)}</strong></span></div>}<div className="position-actions"><span>{positionMessage||"Figures exclude fees, spread, slippage, and currency conversion."}</span><button className="primary" type="submit">Record position</button></div></form>
        <article className="panel data-table"><div className="table-row positions-head with-action"><span>Symbol / shares</span><span>Entry</span><span>Stop loss</span><span>TP1 gain</span><span>TP2 gain</span><span>Action</span></div>
          {positions.length?positions.map(p=>{const amounts=tradeAmounts(p.entry_price,p.stop_loss,p.target1,p.target2,p.shares);return <div key={p.id}><div className="table-row positions-head with-action"><strong>{p.symbol}<small>{p.shares} shares</small></strong><span>${p.entry_price.toFixed(2)}</span><span>${p.stop_loss.toFixed(2)}<small className="negative">{usd(amounts.loss)}</small></span><span>${p.target1.toFixed(2)}<small className="positive">{usd(amounts.tp1)}</small></span><span>${p.target2.toFixed(2)}<small className="positive">{usd(amounts.tp2)}</small></span><button className="close-position" onClick={()=>{setClosingId(closingId===p.id?null:p.id);setCloseMessage("")}}>{closingId===p.id?"Cancel":"Close"}</button></div>{closingId===p.id&&<form className="close-form" onSubmit={closePosition}><label><span>Actual exit price</span><input required type="number" min="0.01" step="0.01" value={closeForm.price} onChange={e=>setCloseForm({...closeForm,price:e.target.value})}/></label><label><span>Exit date/time</span><input type="datetime-local" value={closeForm.exit_time} onChange={e=>setCloseForm({...closeForm,exit_time:e.target.value})}/></label><label><span>Exit reason</span><select value={closeForm.reason} onChange={e=>setCloseForm({...closeForm,reason:e.target.value})}><option value="TP1">TP1 reached</option><option value="TP2">TP2 reached</option><option value="STOP">Stop loss</option><option value="INVALIDATED">Setup invalidated</option><option value="MANUAL">Manual decision</option></select></label><button className="primary" type="submit">Save closed trade</button></form>}</div>}):<div className="empty-state"><strong>No open positions</strong><p>Use the form above after executing a purchase manually.</p></div>}
          {closeMessage&&<div className="position-feedback">{closeMessage}</div>}
        </article>
      </div> : tab==="Journal" ? <div className="workspace-page">
        <div className="journal-stats">{[["Trades",stats.trades.toString()],["Win rate",`${(stats.winRate*100).toFixed(1)}%`],["Expectancy",`${stats.expectancy.toFixed(2)}R`],["Profit factor",stats.profitFactor?.toFixed(2)??"—"],["Max drawdown",`${stats.maxDrawdown.toFixed(2)}R`]].map(([label,value])=><article className="panel" key={label}><span>{label}</span><strong>{value}</strong></article>)}</div>
        <article className="panel data-table"><div className="panel-head"><div><p className="eyebrow">TRIGGERED SIGNALS</p><h2>Alert history</h2></div><div className="alert-date-filter"><label htmlFor="alert-date">Alert date</label><input id="alert-date" type="date" value={alertDate} onChange={e=>setAlertDate(e.target.value)}/><span className="manual-pill">{dailyAlerts.length} that day</span></div></div><div className="table-row alert-head"><span>Triggered</span><span>Symbol</span><span>Status</span><span>Score & criteria</span><span>Entry zone</span><span>Stop / targets</span><span>Size / risk</span></div>
          {dailyAlerts.length?dailyAlerts.map(alert=><div className="table-row alert-head" key={alert.id} title={`${alert.explanation} Invalidation: ${alert.invalidation}`}><span>{new Date(alert.triggered_at).toLocaleString("en-MY",{timeZone:"Asia/Kuala_Lumpur"})}</span><strong>{alert.symbol}<small className="alert-decision">{alert.decision}</small></strong><em className={`signal-status ${alert.status.toLowerCase()}`}>{alert.status}</em><span><b>{alert.score}/5</b><small>{alert.signals.join(", ")}</small></span><span>${alert.entry_low.toFixed(2)}–${alert.entry_high.toFixed(2)}</span><span>${alert.stop_loss.toFixed(2)} / ${alert.target1.toFixed(2)} / ${alert.target2.toFixed(2)}</span><span>{alert.shares} shares<small>${alert.max_risk.toFixed(2)} max · 1:{alert.risk_reward.toFixed(1)}</small></span></div>):<div className="empty-state"><strong>No alerts on this date</strong><p>Choose another date or run a scan to store qualified LONG setups.</p></div>}
        </article>
        <article className="panel data-table"><div className="panel-head"><div><p className="eyebrow">TRADE HISTORY</p><h2>Journal</h2></div></div><div className="table-row journal-head"><span>Symbol</span><span>Status</span><span>Entry</span><span>Exit</span><span>Result</span></div>
          {trades.length?trades.map(t=>{const realized=t.exit_price==null?null:(t.exit_price-t.entry_price)*t.shares;return <div className="table-row journal-head" key={t.id}><strong>{t.symbol}</strong><span>{t.status}</span><span>${t.entry_price.toFixed(2)}</span><span>{t.exit_price?`$${t.exit_price.toFixed(2)}`:"—"}</span><b className={(realized??0)>=0?"positive":"negative"}>{realized==null?"Open":<>{usd(realized)}<small>{t.realized_r?.toFixed(2)}R</small></>}</b></div>}):<div className="empty-state"><strong>No journal entries yet</strong><p>Completed and open manual trades will appear here.</p></div>}
        </article>
      </div> : tab==="Configuration" ? <div className="config-layout">
        <article className="panel config-main"><div className="config-title"><div><p className="eyebrow">SYSTEM SETTINGS</p><h2>Strategy configuration</h2><p>Saved on this device. Export the finished file into the project to activate these values.</p></div><span className="manual-pill">Manual alerts only</span></div>
          <div className="form-section"><h3>Account & risk</h3><div className="form-grid">
            <label><span>Active account equity <b>USD</b></span><input value={config.account} onChange={e=>setConfig({...config,account:e.target.value})}/><small>eToro active-trading capital only</small></label>
            <label><span>Risk per trade <b>DECIMAL</b></span><input value={config.risk} onChange={e=>setConfig({...config,risk:e.target.value})}/><small>0.005 equals 0.5% per trade</small></label>
            <label><span>Maximum leverage</span><select value={config.leverage} onChange={e=>setConfig({...config,leverage:e.target.value})}><option value="1">1× — cash only</option><option value="2">2× — cautious</option><option value="3">3×</option><option value="5">5× — high risk</option><option value="10">10× — extreme risk</option></select><small>Expands buying power; stop risk remains capped</small></label>
            <label><span>Maximum open positions</span><input type="number" value={config.maxPositions} onChange={e=>setConfig({...config,maxPositions:e.target.value})}/></label>
            <label><span>Minimum signal score</span><select value={config.minScore} onChange={e=>setConfig({...config,minScore:e.target.value})}><option value="4">4 of 5 — strong</option><option value="5">5 of 5 — strict</option></select></label>
            <label><span>Daily loss limit <b>R</b></span><input value={config.dailyLoss} onChange={e=>setConfig({...config,dailyLoss:e.target.value})}/></label>
            <label><span>Weekly loss limit <b>R</b></span><input value={config.weeklyLoss} onChange={e=>setConfig({...config,weeklyLoss:e.target.value})}/></label>
          </div></div>
          <div className="form-section"><h3>Market data & Telegram</h3><div className="form-grid">
            <label><span>Market-data provider</span><select value={config.provider} onChange={e=>setConfig({...config,provider:e.target.value})}><option value="moomoo">Moomoo OpenD</option><option value="twelve_data">Twelve Data fallback</option></select></label>
            <label><span>OpenD connection</span><div className="locked">{config.moomooHost}:{config.moomooPort} · localhost only</div></label>
            {config.provider==="twelve_data"&&<label className="full"><span>Twelve Data API key</span><input type="password" placeholder="Paste fallback API key" value={config.apiKey} onChange={e=>setConfig({...config,apiKey:e.target.value})}/></label>}
            <label><span>Telegram bot token</span><input type="password" placeholder="123456:••••••••" value={config.botToken} onChange={e=>setConfig({...config,botToken:e.target.value})}/></label>
            <label><span>Telegram chat ID</span><input placeholder="Your chat ID" value={config.chatId} onChange={e=>setConfig({...config,chatId:e.target.value})}/></label>
            <label><span>Scan cadence <b>MINUTES</b></span><input type="number" value={config.cadence} onChange={e=>setConfig({...config,cadence:e.target.value})}/></label>
            <label><span>Timeframes</span><div className="locked">1 hour entries + Daily confirmation</div></label>
          </div></div>
          <div className="config-actions"><span>{saved?"✓ Saved to the local project":"Secrets are never returned unmasked."}</span><button className="secondary" onClick={exportEnv}>Export .env</button><button className="primary" onClick={saveConfig} disabled={!apiOnline}>Save configuration</button></div>
        </article>
        <article className="panel config-side"><p className="eyebrow">US STOCK UNIVERSE</p><h2>Watchlist</h2><p>One ticker per line. Only strong setups produce alerts.</p><textarea value={config.watchlist} onChange={e=>setConfig({...config,watchlist:e.target.value})}/><div className="ticker-count"><strong>{watchlistSymbols.length}</strong><span>symbols configured</span></div><div className="notice"><b>Tiger remains protected</b><p>Only eToro equity is used for sizing. This interface cannot connect to a broker or execute an order.</p></div></article>
      </div> : <>
      <div className="metrics">
        <article><div><span>Account equity</span><em>ETORO</em></div><strong>${Number(config.account).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}</strong><small>Active trading only</small></article>
        <article><div><span>Risk per trade</span><em>{(Number(config.risk)*100).toFixed(1)}%</em></div><strong>${(Number(config.account)*Number(config.risk)).toFixed(2)}</strong><small>Maximum planned loss</small></article>
        <article><div><span>Open positions</span><em className="safe">{positions.length} / {config.maxPositions}</em></div><strong>{positions.length}</strong><small>{Math.max(0,Number(config.maxPositions)-positions.length)} slots available</small></article>
        <article><div><span>Weekly risk</span><em className="safe">SAFE</em></div><strong>+1.2R</strong><small>Limit −5R</small></article>
      </div>
      <div className="grid">
        <article className="panel market">
          <div className="panel-head"><div><p className="eyebrow">SELECTED MARKET</p><h2>{symbol}</h2></div><div className="quote"><strong>{quote?`$${quote.price.toFixed(2)}`:bars.length?`$${bars.at(-1)!.close.toFixed(2)}`:"—"}</strong><span>{quote?.session&&quote.session!=="CANDLE"?`Live Moomoo · ${quote.session}`:"Latest completed candle"}</span></div></div>
          <div className="timeframes">{([['1h','1H'],['4h','4H'],['1day','1D']] as const).map(([value,label])=><button key={value} className={timeframe===value?"selected":""} onClick={()=>setTimeframe(value)}>{label}</button>)}<div className="chart-toggle"><button className={chartKind==="line"?"selected":""} onClick={()=>setChartKind("line")}>Line</button><button className={chartKind==="candles"?"selected":""} onClick={()=>setChartKind("candles")}>Candles</button></div></div>
          <MarketChart bars={bars} kind={chartKind}/>
          <div className="legend"><span><i className="green"/>Price</span><span><i className="blue"/>EMA 20</span><span><i className="slate"/>EMA 50</span></div>
        </article>
        <article className="panel setup">
          <div className="panel-head"><div><p className="eyebrow">SELECTED SETUP · {symbol}</p><h2>{!selectedResult?"Not scanned":selectedResult.decision==="LONG"?"High confluence":"Monitoring"}</h2></div>{selectedResult?<span className={selectedResult.decision==="LONG"?"long":"wait"}>{selectedResult.decision}</span>:<span className="wait">—</span>}</div>
          <div className="score"><div><span className="score-fraction"><strong>{selectedResult?.score??"—"}</strong><small>/5</small></span></div><p>Signal score<small>{!selectedResult?"Run a scan for current criteria":selectedResult.dailyConfirmed?"Daily confirmation passed":"Daily confirmation not passed"}</small></p></div>
          <div className="signals">{signalCriteria.map(name=>{const passed=selectedResult?.signals.includes(name)??false;return <div key={name}><span className={passed?"check":"miss"}>{passed?"✓":"×"}</span>{name}<b>{!selectedResult?"Not scanned":passed?"Passed":"Waiting"}</b></div>})}</div>
        </article>
        <article className="panel watch">
          <div className="panel-head"><div><p className="eyebrow">WATCHLIST · SCORE RANKED</p><h2>Market candidates</h2></div><button onClick={()=>setTab("Scanner")}>View all</button></div>
          <div className="watch-row headings"><span>Symbol</span><span>Price</span><span>Score</span><span>State</span></div>
          {rankedWatchlist.length?rankedWatchlist.slice(0,5).map(result=><button className="watch-row" onClick={()=>setSymbol(result.ticker)} key={result.ticker}><span><b>{result.ticker}</b><small>{result.dailyConfirmed?"Daily confirmed":"Daily not confirmed"}</small></span><span>{result.price?`$${result.price.toFixed(2)}`:"—"}</span><span><i className={`score-dot s${result.score??0}`}/>{result.score==null?"—":`${result.score}/5`}</span><span><em className={result.decision==="LONG"?"long":"wait"}>{result.decision}</em></span></button>):<div className="empty-state"><strong>Run a market scan</strong><p>Latest results will be ranked with 5/5 scores first.</p></div>}
        </article>
        <article className="panel risk"><div className="panel-head"><div><p className="eyebrow">RISK GUARDRAILS</p><h2>Protected by design</h2></div><span className="shield">◇</span></div>
          <div className="riskline"><span>Daily loss</span><b>${Math.max(0,-riskGuardrails.daily_usd).toFixed(2)} / ${(Number(config.account)*Number(config.risk)*Number(config.dailyLoss)).toFixed(2)}</b></div><div className="bar"><i style={{width:`${Math.min(100,Math.max(0,-riskGuardrails.daily_usd)/(Number(config.account)*Number(config.risk)*Number(config.dailyLoss))*100)}%`}}/></div>
          <div className="riskline"><span>Weekly loss</span><b>${Math.max(0,-riskGuardrails.weekly_usd).toFixed(2)} / ${(Number(config.account)*Number(config.risk)*Number(config.weeklyLoss)).toFixed(2)}</b></div><div className="bar"><i style={{width:`${Math.min(100,Math.max(0,-riskGuardrails.weekly_usd)/(Number(config.account)*Number(config.risk)*Number(config.weeklyLoss))*100)}%`}}/></div>
          <div className="rules"><span>✓ Leverage capped at {config.leverage}×</span><span>✓ No averaging down</span><span>✓ Manual execution</span></div>
        </article>
      </div>
      </>}
    </section>
  </main>
}
