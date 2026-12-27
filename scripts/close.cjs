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
console.log(JSON.stringify({metrics,signals}));