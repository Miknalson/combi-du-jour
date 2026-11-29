/* Tickets « Basket » et « Tennis » : victoires Winamax les plus sûres, cote totale 1,50 à 2,20 (demandé par Nano le 29/11/2026 :
   « J'ai jamais de pronostics en basket et tennis »). Un ticket par sport et par jour, 1 à 3 victoires à 55 % mini chacune,
   chance du ticket 50 % mini, la plus haute possible. Cotes Winamax France relevées par OddsPapi (matchs des 30 prochaines heures).
   Basket : NBA seulement, tennis : simples hors Challenger/ITF, pour que les résultats arrivent tout seuls (ESPN) et règlent le ticket.
   Mise fictive 50 €, aucune mise réelle. */
(function(root,factory){if(typeof module==='object'&&module.exports)module.exports=factory(require('./safe-multi-engine'),require('./paper-engine'));else root.BasketTennis=factory(root.SafeMulti,root.PaperTests);})(typeof globalThis!=='undefined'?globalThis:this,function(Safe,Paper){
'use strict';
var RULES={version:'basket-tennis-v1',sports:['basket','tennis'],mode:'paper',realMoneyEnabled:false,stake:50,currency:'EUR',
 minOdds:1.50,maxOdds:2.20,minLegProbability:.55,minTicketProbability:.50,minLegs:1,maxLegs:3,maxPool:14,horizonHours:30,quoteMaxAgeMinutes:90,voidAfterHours:72,
 leagues:{basket:'NBA',tennis:'simples, hors Challenger / ITF / UTR'},
 quotes:'cotes Winamax France relevées par OddsPapi, jamais une moyenne de bookmakers ni une cote estimée',
 results:'scores ESPN (NBA, ATP, WTA) ; sélection sans résultat 72 h après le début : annulée'};
var NBA=/\bNBA\b/i,WNBA=/\bWNBA\b/i,MINOR=/challenger|itf|utr|double/i;
function clone(v){return JSON.parse(JSON.stringify(v));}
function recent(t,now){var age=now-Date.parse(t);return Number.isFinite(age)&&age>=0&&age<=RULES.quoteMaxAgeMinutes*60000;}
function eligible(m,sport){if(sport==='basket')return NBA.test(m.league||'')&&!WNBA.test(m.league||'');
 return !MINOR.test(m.league||'')&&!/\//.test(m.home)&&!/\//.test(m.away);}
function candidates(doc,now){var out=[],seen=new Set();if(!doc||doc.status!=='ok'||doc.bookKey!=='winamax_fr'||!RULES.sports.includes(doc.sport))return out;var sport=doc.sport;
 (doc.matches||[]).forEach(function(m){var k=Date.parse(m&&m.kickoff);
  if(!m||m.sport!==sport||m.bookKey!=='winamax_fr'||m.est||!(k>now)||k-now>RULES.horizonHours*3600000||!m.home||!m.away||m.home===m.away||!eligible(m,sport))return;
  (m.markets||[]).filter(function(g){return g&&g.family==='h2h'&&g.bookKey==='winamax_fr'&&!g.est&&recent(g.asOf,now)&&Array.isArray(g.outcomes)&&g.outcomes.length===2;}).forEach(function(g){
   var p=Safe.probabilities(g.outcomes.map(function(o){return o.odds;}));if(!p)return;
   g.outcomes.forEach(function(o,i){if(!['1','2'].includes(o.code)||p[i]+1e-12<RULES.minLegProbability||!(o.odds>1)||o.odds>RULES.maxOdds+1e-9)return;
    var id=sport+'|'+m.id+'|'+m.kickoff+'|'+o.code;if(seen.has(id))return;seen.add(id);
    out.push({id:id,matchId:m.id,sport:sport,gender:m.gender||'unspecified',league:m.league,home:m.home,away:m.away,kickoff:m.kickoff,date:Safe.paris(m.kickoff),code:o.code,label:o.label,o:o.odds,p:p[i],bookKey:'winamax_fr',asOf:g.asOf,marketId:g.id,marketFamily:'h2h',est:false,quoteSource:'api',probabilityMethod:'winamax-power-devig'});});});});
 return out.sort(function(a,b){return b.p-a.p||a.o-b.o||a.id.localeCompare(b.id);}).slice(0,RULES.maxPool);}
function key(s){return String(s||'').trim().toLowerCase();}
function same(a,b){return a.matchId===b.matchId||[a.home,a.away].some(function(n){return [key(b.home),key(b.away)].includes(key(n));});}
// Le ticket de 1 à 3 victoires le plus probable dont la cote Winamax totale est dans la fourchette ; à égalité, moins de sélections.
function choose(pool){var best=null;function consider(legs){if(legs.length<RULES.minLegs)return;var odds=legs.reduce(function(x,l){return x*l.o;},1),p=legs.reduce(function(x,l){return x*l.p;},1);
 if(odds<RULES.minOdds-1e-9||odds>RULES.maxOdds+1e-9||p+1e-12<RULES.minTicketProbability)return;var sig=legs.map(function(l){return l.id;}).sort().join('|');
 if(!best||p>best.p+1e-12||Math.abs(p-best.p)<1e-12&&(legs.length<best.legs.length||legs.length===best.legs.length&&sig<best.signature))best={legs:clone(legs),odds:odds,p:p,signature:sig};}
 (function walk(start,legs){consider(legs);if(legs.length>=RULES.maxLegs)return;
  for(var i=start;i<pool.length;i++){if(legs.some(function(l){return same(l,pool[i]);}))continue;walk(i+1,legs.concat([pool[i]]));}})(0,[]);return best;}
function build(doc,now){var pool=candidates(doc,now);return {day:Safe.paris(now),sport:doc&&doc.sport,ticket:choose(pool),candidates:pool.length,
 source:doc?{sport:doc.sport,status:doc.status,updatedAt:doc.updatedAt,source:doc.source||null,matches:(doc.matches||[]).length}:null};}
function append(journal,built,now){var out=clone(journal||{records:[]});out.records=out.records||[];if(!RULES.sports.includes(built.sport))return out;
 var id=RULES.version+'|'+built.day+'|'+built.sport;if(out.records.some(function(r){return r.id===id||r.day===built.day&&r.method===built.sport;}))return out;
 var t=built.ticket;if(t&&!Paper.verified(t,now))return out;
 out.records.push({id:id,day:built.day,method:built.sport,sport:built.sport,version:RULES.version,createdAt:new Date(now).toISOString(),mode:'paper',unitStake:t?1:0,simulatedStake:t?RULES.stake:0,currency:'EUR',status:t?'pending':'no_pick',minOdds:RULES.minOdds,maxOdds:RULES.maxOdds,odds:t?t.odds:null,probability:t?t.p:null,legs:t?clone(t.legs):[],executionVerified:false,candidates:built.candidates,sourceSnapshots:built.source?[clone(built.source)]:[]});return out;}

// Résultats ESPN : on parcourt la réponse et on garde chaque rencontre à 2 participants (NBA : events[].competitions ;
// tennis : events[].groupings[].competitions), avec le vainqueur quand elle est terminée.
function norm(s){return String(s||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase().replace(/[^a-z0-9, ]/g,' ').replace(/\s+/g,' ').trim();}
// « Parry, Diane » (OddsPapi) -> « diane parry » ; on compare le dernier mot (nom de famille, surnom d'équipe NBA).
function last(name){var s=norm(name);if(s.indexOf(',')>-1){var p=s.split(',');s=(p.slice(1).join(' ')+' '+p[0]).trim();}var w=s.replace(/,/g,' ').split(' ').filter(Boolean);return w[w.length-1]||'';}
function sameName(a,b){var x=last(a),y=last(b);return !!x&&x===y;}
function games(payload){var out=[];(function walk(v){if(!v||typeof v!=='object')return;if(Array.isArray(v)){v.forEach(walk);return;}
 if(Array.isArray(v.competitors)&&v.competitors.length===2){var names=v.competitors.map(function(c){var a=c.athlete||c.team||(c.roster&&c.roster.athletes&&c.roster.athletes[0])||{};return a.displayName||a.fullName||a.name||c.displayName||'';});
  var st=(v.status&&v.status.type)||{};out.push({date:v.date||v.startDate||null,names:names,winner:v.competitors.map(function(c){return c.winner===true;}),completed:st.completed===true||st.state==='post',canceled:/cancel|postpon|walkover|forfeit|retired/i.test(String(st.name||'')+' '+String(st.description||''))&&!v.competitors.some(function(c){return c.winner===true;})});}
 Object.keys(v).forEach(function(k){if(k!=='competitors')walk(v[k]);});})(payload);return out;}
function legResult(l,list){var k=Date.parse(l.kickoff);
 var g=(list||[]).find(function(g){var d=Date.parse(g.date);if(Number.isFinite(d)&&Math.abs(d-k)>36*3600000)return false;
  return sameName(l.home,g.names[0])&&sameName(l.away,g.names[1])||sameName(l.home,g.names[1])&&sameName(l.away,g.names[0]);});
 if(!g||!g.completed)return null;if(g.canceled||!g.winner.some(Boolean))return 'void';
 var pick=l.code==='1'?l.home:l.away,wi=g.winner.indexOf(true);return sameName(pick,g.names[wi])?'won':'lost';}
function settle(record,list,now){if(!record||record.status!=='pending'||!RULES.sports.includes(record.sport))return record;var r=clone(record),changed=false;
 r.legs.forEach(function(l){if(l.result)return;var res=legResult(l,list);if(!res&&now-Date.parse(l.kickoff)>RULES.voidAfterHours*3600000)res='void';if(res){l.result=res;changed=true;}});
 if(!changed)return record;
 if(r.legs.some(function(l){return l.result==='lost';})){r.status='lost';}
 else if(r.legs.every(function(l){return l.result;})){var won=r.legs.filter(function(l){return l.result==='won';});
  if(!won.length)r.status='void';else{r.status='won';if(won.length<r.legs.length){r.originalOdds=r.odds;r.odds=won.reduce(function(x,l){return x*l.o;},1);}}}
 if(r.status!=='pending'){r.resultSource='espn';r.settledAt=new Date(now).toISOString();}return r;}
// Pages ESPN à lire pour une sélection : la date américaine du match peut être la veille de la date UTC (nuit NBA).
function espnUrls(l){var t=Date.parse(l.kickoff);if(!Number.isFinite(t))return [];var paths=l.sport==='basket'?['basketball/nba']:['tennis/atp','tennis/wta'],out=[];
 [0,-1].forEach(function(dd){var d=new Date(t+dd*86400000).toISOString().slice(0,10).replace(/-/g,'');paths.forEach(function(p){out.push('https://site.api.espn.com/apis/site/v2/sports/'+p+'/scoreboard?dates='+d+'&limit=200');});});return out;}
return {rules:clone(RULES),candidates:candidates,choose:choose,build:build,append:append,games:games,legResult:legResult,settle:settle,espnUrls:espnUrls,last:last};
});
