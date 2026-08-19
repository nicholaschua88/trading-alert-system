"use client";

import { useEffect, useState } from "react";

const chart = [196,194,198,201,199,204,207,205,211,214,212,216,220,218,224,227,225,230,232,229,235,238,236,241,244,242,247,251,249,255,258,256,261,264,262,268];

function Sparkline() {
  const min = Math.min(...chart), max = Math.max(...chart);
  const points = chart.map((v,i)=>`${(i/(chart.length-1))*100},${92-((v-min)/(max-min))*72}`).join(" ");
  return <div className="chart-wrap">
    <div className="price-tag">$268.14</div>
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-label="NVDA one hour price chart">
      <defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#64d98b" stopOpacity=".25"/><stop offset="1" stopColor="#64d98b" stopOpacity="0"/></linearGradient></defs>
      <polygon points={`0,100 ${points} 100,100`} fill="url(#fill)"/><polyline points={points} fill="none" stroke="#64d98b" strokeWidth="1.2" vectorEffect="non-scaling-stroke"/>
    </svg>
    <div className="axis"><span>10 AM</span><span>12 PM</span><span>2 PM</span><span>4 PM</span></div>
  </div>
}

export default function Home() {
  const [tab,setTab]=useState("Overview");
  const [symbol,setSymbol]=useState("NVDA");
  const [scanState,setScanState]=useState("Run market scan");
  const [saved,setSaved]=useState(false);
  const [config,setConfig]=useState({account:"2779.14",risk:"0.005",minScore:"4",maxPositions:"3",dailyLoss:"2",weeklyLoss:"5",cadence:"60",apiKey:"",botToken:"",chatId:"",watchlist:"AAPL\nMSFT\nNVDA\nAMZN\nMETA\nGOOG\nAVGO\nTSLA\nAMD\nSPY\nQQQ"});
  useEffect(()=>{const value=window.localStorage.getItem("northstar-config");if(value)setConfig(JSON.parse(value))},[]);
  const saveConfig=()=>{window.localStorage.setItem("northstar-config",JSON.stringify(config));setSaved(true);setTimeout(()=>setSaved(false),2200)};
  const exportEnv=()=>{const text=`TWELVE_DATA_API_KEY=${config.apiKey}\nTELEGRAM_BOT_TOKEN=${config.botToken}\nTELEGRAM_CHAT_ID=${config.chatId}\nACCOUNT_SIZE_USD=${config.account}\nRISK_PER_TRADE=${config.risk}\nMIN_SCORE=${config.minScore}\nMAX_OPEN_POSITIONS=${config.maxPositions}\nMAX_DAILY_LOSS_R=${config.dailyLoss}\nMAX_WEEKLY_LOSS_R=${config.weeklyLoss}\nSCAN_INTERVAL=1h\nCONFIRMATION_INTERVAL=1day\nCADENCE_MINUTES=${config.cadence}\n`;const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([text],{type:"text/plain"}));a.download=".env";a.click();URL.revokeObjectURL(a.href)};
  const runScan=()=>{setScanState("Scanning 31 symbols…");setTimeout(()=>setScanState("Scan complete · 1 setup"),1800);setTimeout(()=>setScanState("Run market scan"),4500)};
  return <main>
    <aside>
      <div className="brand"><div className="brand-mark">N</div><div><strong>Northstar</strong><small>Trading alerts</small></div></div>
      <nav>{["Overview","Scanner","Positions","Journal","Configuration"].map((item,i)=><button key={item} className={tab===item?"active":""} onClick={()=>setTab(item)}><span>{["⌁","⌕","◫","≡","⚙"][i]}</span>{item}</button>)}</nav>
      <div className="guardrail"><span className="pulse"/><div><strong>Manual mode</strong><small>No broker execution</small></div></div>
      <div className="account"><div className="avatar">NS</div><div><strong>eToro Active</strong><small>$2,779.14 equity</small></div><span>···</span></div>
    </aside>
    <section className="content">
      <header><div><p className="eyebrow">Wednesday, 19 August</p><h1>{tab}</h1></div><div className="header-actions"><button className="icon-btn">◌</button><button className="scan-btn" onClick={runScan}><span>▶</span> {scanState}</button></div></header>
      <div className="status-strip"><span className="pulse"/><strong>Scanner ready</strong><span>1H entries · Daily confirmation · 31 symbols</span><time>Next scan in 42 min</time></div>
      {tab==="Configuration" ? <div className="config-layout">
        <article className="panel config-main"><div className="config-title"><div><p className="eyebrow">SYSTEM SETTINGS</p><h2>Strategy configuration</h2><p>Saved on this device. Export the finished file into the project to activate these values.</p></div><span className="manual-pill">Manual alerts only</span></div>
          <div className="form-section"><h3>Account & risk</h3><div className="form-grid">
            <label><span>Active account equity <b>USD</b></span><input value={config.account} onChange={e=>setConfig({...config,account:e.target.value})}/><small>eToro active-trading capital only</small></label>
            <label><span>Risk per trade <b>DECIMAL</b></span><input value={config.risk} onChange={e=>setConfig({...config,risk:e.target.value})}/><small>0.005 equals 0.5% per trade</small></label>
            <label><span>Maximum open positions</span><input type="number" value={config.maxPositions} onChange={e=>setConfig({...config,maxPositions:e.target.value})}/></label>
            <label><span>Minimum signal score</span><select value={config.minScore} onChange={e=>setConfig({...config,minScore:e.target.value})}><option value="4">4 of 5 — strong</option><option value="5">5 of 5 — strict</option></select></label>
            <label><span>Daily loss limit <b>R</b></span><input value={config.dailyLoss} onChange={e=>setConfig({...config,dailyLoss:e.target.value})}/></label>
            <label><span>Weekly loss limit <b>R</b></span><input value={config.weeklyLoss} onChange={e=>setConfig({...config,weeklyLoss:e.target.value})}/></label>
          </div></div>
          <div className="form-section"><h3>Data & Telegram</h3><div className="form-grid">
            <label className="full"><span>Twelve Data API key</span><input type="password" placeholder="Paste API key" value={config.apiKey} onChange={e=>setConfig({...config,apiKey:e.target.value})}/></label>
            <label><span>Telegram bot token</span><input type="password" placeholder="123456:••••••••" value={config.botToken} onChange={e=>setConfig({...config,botToken:e.target.value})}/></label>
            <label><span>Telegram chat ID</span><input placeholder="Your chat ID" value={config.chatId} onChange={e=>setConfig({...config,chatId:e.target.value})}/></label>
            <label><span>Scan cadence <b>MINUTES</b></span><input type="number" value={config.cadence} onChange={e=>setConfig({...config,cadence:e.target.value})}/></label>
            <label><span>Timeframes</span><div className="locked">1 hour entries + Daily confirmation</div></label>
          </div></div>
          <div className="config-actions"><span>{saved?"✓ Configuration saved on this device":"Secrets stay masked in the interface."}</span><button className="secondary" onClick={exportEnv}>Export .env</button><button className="primary" onClick={saveConfig}>Save configuration</button></div>
        </article>
        <article className="panel config-side"><p className="eyebrow">US STOCK UNIVERSE</p><h2>Watchlist</h2><p>One ticker per line. Only strong setups produce alerts.</p><textarea value={config.watchlist} onChange={e=>setConfig({...config,watchlist:e.target.value})}/><div className="ticker-count"><strong>{config.watchlist.split("\n").filter(Boolean).length}</strong><span>symbols configured</span></div><div className="notice"><b>Tiger remains protected</b><p>Only eToro equity is used for sizing. This interface cannot connect to a broker or execute an order.</p></div></article>
      </div> : <>
      <div className="metrics">
        <article><div><span>Account equity</span><em>ETORO</em></div><strong>$2,779.14</strong><small>Active trading only</small></article>
        <article><div><span>Risk per trade</span><em>0.5%</em></div><strong>$13.90</strong><small>Maximum planned loss</small></article>
        <article><div><span>Open positions</span><em className="safe">1 / 3</em></div><strong>1</strong><small>2 slots available</small></article>
        <article><div><span>Weekly risk</span><em className="safe">SAFE</em></div><strong>+1.2R</strong><small>Limit −5R</small></article>
      </div>
      <div className="grid">
        <article className="panel market">
          <div className="panel-head"><div><p className="eyebrow">SELECTED MARKET</p><h2>{symbol} <span>{symbol==="NVDA"?"NVIDIA":symbol==="AAPL"?"Apple":"Microsoft"}</span></h2></div><div className="quote"><strong>{symbol==="NVDA"?"$268.14":symbol==="AAPL"?"$231.42":"$522.08"}</strong><span>+2.84% today</span></div></div>
          <div className="timeframes"><button className="selected">1H</button><button>4H</button><button>1D</button><span>Daily trend <b>Confirmed</b></span></div>
          <Sparkline/>
          <div className="legend"><span><i className="green"/>Price</span><span><i className="blue"/>EMA 20</span><span><i className="slate"/>EMA 50</span></div>
        </article>
        <article className="panel setup">
          <div className="panel-head"><div><p className="eyebrow">TOP SETUP</p><h2>High confluence</h2></div><span className="long">LONG</span></div>
          <div className="score"><div><strong>4</strong><span>/5</span></div><p>Signal score<small>Daily confirmation passed</small></p></div>
          <div className="signals">{[["EMA trend",true],["RSI (14)",true],["MACD",true],["Bollinger Bands",true],["Volume",false]].map(([n,ok])=><div key={String(n)}><span className={ok?"check":"miss"}>{ok?"✓":"×"}</span>{n}<b>{ok?"Passed":"Waiting"}</b></div>)}</div>
          <button className="review">Review setup →</button>
        </article>
        <article className="panel watch">
          <div className="panel-head"><div><p className="eyebrow">WATCHLIST</p><h2>Market candidates</h2></div><button>View all</button></div>
          <div className="watch-row headings"><span>Symbol</span><span>Price</span><span>Score</span><span>State</span></div>
          {[["NVDA","$268.14","4/5","LONG"],["AAPL","$231.42","3/5","WAIT"],["MSFT","$522.08","3/5","WAIT"],["META","$774.16","2/5","WAIT"]].map((r,i)=><button className="watch-row" onClick={()=>setSymbol(r[0])} key={r[0]}><span><b>{r[0]}</b><small>{["NVIDIA","Apple","Microsoft","Meta"][i]}</small></span><span>{r[1]}</span><span><i className={`score-dot s${r[2][0]}`}/>{r[2]}</span><span><em className={r[3]==="LONG"?"long":"wait"}>{r[3]}</em></span></button>)}
        </article>
        <article className="panel risk"><div className="panel-head"><div><p className="eyebrow">RISK GUARDRAILS</p><h2>Protected by design</h2></div><span className="shield">◇</span></div>
          <div className="riskline"><span>Daily loss</span><b>$0.00 / $27.79</b></div><div className="bar"><i style={{width:"0%"}}/></div>
          <div className="riskline"><span>Weekly loss</span><b>$0.00 / $69.48</b></div><div className="bar"><i style={{width:"0%"}}/></div>
          <div className="rules"><span>✓ No leverage</span><span>✓ No averaging down</span><span>✓ Manual execution</span></div>
        </article>
      </div>
      </>}
    </section>
  </main>
}
