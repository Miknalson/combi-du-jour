// Tickets « Basket » et « Tennis » fictifs (victoires Winamax, cote 1,50 à 2,20) : figés une fois par jour juste après le relevé
// OddsPapi du matin, puis réglés avec les résultats ESPN (NBA, ATP, WTA). Aucune clé, aucune mise réelle.
const fs=require('node:fs'),path=require('node:path'),T=require('../basket-tennis-engine');
const root=path.resolve(__dirname,'..'),file=path.join(root,'data/basket-tennis-tests.json'),now=Number(process.env.BASKET_TENNIS_NOW)||Date.now();
function read(f,fallback){try{return JSON.parse(fs.readFileSync(f,'utf8'));}catch(e){return fallback;}}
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
 console.log('Basket et tennis : '+lines.join(' · ')+(urls.length?' · '+list.length+' rencontres ESPN lues':''));
}
main().catch(e=>{console.error('Basket et tennis : '+e.message);process.exitCode=1;});
