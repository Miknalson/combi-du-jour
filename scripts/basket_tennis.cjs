// Tickets « Basket » et « Tennis » fictifs (victoires Winamax, cote 1,50 à 2,20) : figés une fois par jour juste après le relevé
// OddsPapi du matin, puis réglés avec les résultats ESPN (NBA, ATP, WTA). Aucune clé, aucune mise réelle.
const fs=require('node:fs'),path=require('node:path'),T=require('../basket-tennis-engine');
const root=path.resolve(__dirname,'..'),file=path.join(root,'data/basket-tennis-tests.json'),now=Number(process.env.BASKET_TENNIS_NOW)||Date.now();
function read(f,fallback){try{return JSON.parse(fs.readFileSync(f,'utf8'));}catch(e){return fallback;}}
// ESPN ne couvre que la NBA et le tennis ATP/WTA : une sélection d'une autre ligue (Eurocup, championnats féminins…)
// n'est jamais annulée faute de résultat, elle attend un règlement à la main.
function espnCovered(l){return l.sport==='tennis'||/\bNBA\b/i.test(l.league||'')&&!/\bWNBA\b/i.test(l.league||'');}
function settleV2(record,list,now){if(!record||record.status!=='pending'||!T.rules.sports.includes(record.sport))return record;
 const r=JSON.parse(JSON.stringify(record));let changed=false;
 r.legs.forEach(l=>{if(l.result)return;let res=T.legResult(l,list);if(!res&&espnCovered(l)&&now-Date.parse(l.kickoff)>T.rules.voidAfterHours*3600000)res='void';if(res){l.result=res;changed=true;}});
 if(!changed)return record;
 if(r.legs.some(l=>l.result==='lost'))r.status='lost';
 else if(r.legs.every(l=>l.result)){const won=r.legs.filter(l=>l.result==='won');if(!won.length)r.status='void';else{r.status='won';if(won.length<r.legs.length){r.originalOdds=r.odds;r.odds=won.reduce((x,l)=>x*l.o,1);}}}
 if(r.status!=='pending'){r.resultSource='espn';r.settledAt=new Date(now).toISOString();}return r;}
async function main(){
 let journal=read(file,{schemaVersion:1,manifest:{rules:T.rules,startedAt:new Date(now).toISOString()},records:[]});
 const lines=[];
 for(const sport of T.rules.sports){
  const doc=read(path.join(root,'data/sports',sport+'.json'),null),age=doc?now-Date.parse(doc.updatedAt):NaN;
  const fresh=doc&&doc.status==='ok'&&String(doc.source||'').startsWith('OddsPapi')&&age>=0&&age<=T.rules.quoteMaxAgeMinutes*60000;
  if(!fresh){lines.push(sport+' : pas de relevé Winamax récent, rien de nouveau');continue;}
  const built=T.build(doc,now),before=journal.records.length;journal=T.append(journal,built,now);
  const t=built.ticket;
  lines.push(journal.records.length===before?sport+' : ticket du jour déjà figé':t?sport+' : '+t.legs.map(l=>l.home+' – '+l.away+' : '+l.label+' ('+l.o+')').join(' + ')+' · cote '+t.odds.toFixed(2)+' · '+Math.round(100*t.p)+' %':sport+' : aucun ticket dans la fourchette ('+built.candidates+' victoires candidates)');
 }
 // Résultats : seulement pour les tickets en attente dont un match a commencé depuis plus de 2 h.
 const pending=journal.records.filter(r=>r.status==='pending'&&r.legs.some(l=>!l.result&&now-Date.parse(l.kickoff)>2*3600000));
 const urls=[...new Set(pending.flatMap(r=>r.legs.filter(l=>!l.result).flatMap(T.espnUrls)))].slice(0,12),list=[];
 for(const u of urls){try{const res=await fetch(u,{signal:AbortSignal.timeout(20000)});if(res.ok)list.push(...T.games(await res.json()));}catch(e){lines.push('résultats ESPN indisponibles pour une page');}}
 journal.records=journal.records.map(r=>T.settle(r,list,now));
 fs.writeFileSync(file,JSON.stringify(journal,null,2)+'\n');
 // Tickets Safe basket/tennis du journal multisport (paper-tests-v2.json) : ce journal ne règle que le football,
 // ils restaient « en attente » pour toujours (vu par Nano le 21/12/2026). On les règle ici avec les mêmes résultats ESPN.
 const v2file=path.join(root,'data/paper-tests-v2.json'),v2=read(v2file,null);
 if(v2&&Array.isArray(v2.records)){
  const open=v2.records.filter(r=>r.status==='pending'&&T.rules.sports.includes(r.sport)&&r.legs.some(l=>!l.result&&now-Date.parse(l.kickoff)>2*3600000));
  const more=[...new Set(open.flatMap(r=>r.legs.filter(l=>!l.result&&espnCovered(l)).flatMap(T.espnUrls)))].filter(u=>!urls.includes(u)).slice(0,12);
  for(const u of more){try{const res=await fetch(u,{signal:AbortSignal.timeout(20000)});if(res.ok)list.push(...T.games(await res.json()));}catch(e){}}
  let n=0;v2.records=v2.records.map(r=>{const s=settleV2(r,list,now);if(s!==r&&s.status!=='pending')n++;return s;});
  if(n){fs.writeFileSync(v2file,JSON.stringify(v2,null,2)+'\n');lines.push(n+' ticket(s) Safe basket/tennis réglé(s)');}
  const left=v2.records.filter(r=>r.status==='pending'&&T.rules.sports.includes(r.sport)).length;if(left)lines.push(left+' Safe basket/tennis en attente');
 }
 // Résultats basket/tennis publiés pour régler les vrais paris enregistrés sur le téléphone (bet-results.js, data/sport-results.json).
 {const recent=[0,1,2].map(d=>new Date(now-d*86400000).toISOString().slice(0,10).replace(/-/g,''));
  const extra=recent.flatMap(d=>['basketball/nba','tennis/atp','tennis/wta'].map(p=>'https://site.api.espn.com/apis/site/v2/sports/'+p+'/scoreboard?dates='+d+'&limit=200'));
  for(const u of extra){try{const res=await fetch(u,{signal:AbortSignal.timeout(20000)});if(res.ok)list.push(...T.games(await res.json()));}catch(e){}}
  const out=read(path.join(root,'data/sport-results.json'),{legs:{},games:[]}),legs=Object.assign({},out.legs||{});
  for(const f of ['data/basket-tennis-tests.json','data/paper-tests-v2.json']){const j=read(path.join(root,f),null);
   for(const r of (j&&j.records)||[])for(const l of r.legs||[])if(l.result&&/^(basket|tennis)$/.test(l.sport||''))legs[l.matchId+'|'+l.code]=l.result;}
  const seen=new Set(),games=[];
  for(const g of list.concat(out.games||[])){if(!g.completed||!Array.isArray(g.names))continue;const w=Array.isArray(g.winner)?g.winner.indexOf(true):g.winner;if(!(w===0||w===1))continue;
   const k=g.names.join('|')+'|'+String(g.date).slice(0,10);if(seen.has(k)||now-Date.parse(g.date)>45*86400000)continue;seen.add(k);games.push({date:g.date,names:g.names,winner:w,completed:true});}
  fs.writeFileSync(path.join(root,'data/sport-results.json'),JSON.stringify({source:'journaux réglés + ESPN (NBA, ATP, WTA)',legs,games},null,1)+'\n');}
 console.log('Basket et tennis : '+lines.join(' · ')+(urls.length?' · '+list.length+' rencontres ESPN lues':''));
}
main().catch(e=>{console.error('Basket et tennis : '+e.message);process.exitCode=1;});
