// Read only completed trading sessions. Reuse the dashboard's screening engine.
const fs=require('node:fs');
const {STRATEGIES,validBars,hits,replay}=require('../app.js');
const {date,series}=JSON.parse(fs.readFileSync(0,'utf8'));
const rows=[];
for(const [code,bars] of Object.entries(series)){
  const k=bars.filter(b=>b.date<=date).slice(-250);
  if(!validBars(k)||k.at(-1).date!==date)continue;
  rows.push({code,k,hits:k.map((_,i)=>i<30?[]:hits(k,i))});
}
const stats=replay(rows);
const signals=Object.fromEntries(rows.map(x=>[x.code,x.hits.at(-1).map(s=>STRATEGIES[s].name)]));
const metrics=Object.fromEntries(Object.entries(stats).map(([s,t])=>[STRATEGIES[s].name,t]));
// Price levels are for the next session only. No assumption about purchase cost.
function nextSession({k,hits:history}){
  const close=k.at(-1).close, bars=k.slice(-15);
  const atr=bars.slice(1).reduce((sum,b,i)=>sum+
    Math.max(b.high,bars[i].close)-Math.min(b.low,bars[i].close),0)/14;
  if(!(atr>0))return null;
  const recent=k.slice(-61);
  const returns=recent.slice(1).map((b,i)=>b.close/recent[i].close-1).sort((a,b)=>a-b);
  const quantile=p=>close*(1+returns[Math.floor((returns.length-1)*p)]);
  const floor=Math.min(...k.slice(-5).map(b=>b.low));
  const ceiling=Math.max(...k.slice(-20).map(b=>b.high));
  const stop=floor-.15*atr;
  const trim=ceiling>close+.25*atr?ceiling:close+atr;
  const round=v=>Math.round(v*100)/100;
  if(round(stop)<=0||round(stop)>=close||round(trim)<=close)return null;
  const ma=n=>k.slice(-n).reduce((s,b)=>s+b.close,0)/n;
  const bias=close>ma(5)&&ma(5)>ma(20)?'偏强':close<ma(5)&&ma(5)<ma(20)?'偏弱':'震荡';
  return {close,atr:round(atr),stop:round(stop),trim:round(trim),bias,
    low:round(quantile(.2)),high:round(quantile(.8)),sessions:returns.length,
    qualified:history.at(-1).filter(s=>stats[s].passed).map(s=>STRATEGIES[s].name)};
}
const plans=Object.fromEntries(rows.map(x=>[x.code,nextSession(x)]).filter(([,v])=>v));
console.log(JSON.stringify({metrics,signals,plans}));