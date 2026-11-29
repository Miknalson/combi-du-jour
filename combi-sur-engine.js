/* Ticket « Combiné très sûr » : 2 ou 3 victoires football très sûres (70 % mini chacune), cote Winamax totale 1,50 à 2,20,
   à jouer à part du Réel (demandé par Nano le 29/11/2026 : « des combinés de très sûr, 2 à 3 matchs très sûrs à jouer séparément »).
   Il passe juste après le Réel (ticket-spread.js) : jamais un match en commun avec le Réel.
   Rétro-test 34 jours (24/10–28/11, victoires, 50 €) : ticket ~20 jours sur 34, gagné 14 fois pour ~12 attendues (+95 €, en partie chanceux).
   Sélections 80 % : 5 jours seulement ; 75 % : moins bon. Ticket 50 % mini. Aucune mise réelle. */
(function(root,factory){if(typeof module==='object'&&module.exports)module.exports=factory(require('./safe-multi-engine'),require('./paper-engine'));else root.CombiSur=factory(root.SafeMulti,root.PaperTests);})(typeof globalThis!=='undefined'?globalThis:this,function(Safe,Paper){
'use strict';
var RULES={version:'combi-sur-v1',sport:'football',mode:'paper',realMoneyEnabled:false,stake:50,currency:'EUR',
 minOdds:1.50,maxOdds:2.20,minLegProbability:.70,minTicketProbability:.50,minLegs:2,maxLegs:3,maxPool:12,families:['h2h'],codes:['1','2'],quoteMaxAgeMinutes:60,
 quotes:'cotes Winamax France relevées par API, jamais une moyenne de bookmakers ni une cote estimée'};
function clone(v){return JSON.parse(JSON.stringify(v));}
function recent(t,now){var age=now-Date.parse(t);return Number.isFinite(age)&&age>=0&&age<=RULES.quoteMaxAgeMinutes*60000;}
function candidates(matches,now,day){var out=[],seen=new Set();(matches||[]).forEach(function(m){
 if(!m||m.sport!=='football'||!Safe.valid(m,now,day)||!recent(m.asOf,now))return;
 (m.markets||[]).filter(function(g){return RULES.families.includes(g.family)&&Safe.marketValid(g,m,now)&&recent(g.asOf,now);}).forEach(function(g){
  var p=Safe.probabilities(g.outcomes.map(function(o){return o.odds;}));if(!p)return;
  g.outcomes.forEach(function(o,i){if(!RULES.codes.includes(o.code)||p[i]+1e-12<RULES.minLegProbability||!(o.odds>1)||o.odds>RULES.maxOdds+1e-9)return;
   var id='football|'+m.id+'|'+m.kickoff+'|'+g.id+'|'+o.code;if(seen.has(id))return;seen.add(id);
   out.push({id:id,matchId:m.id,sport:'football',gender:m.gender||'unspecified',league:m.league,home:m.home,away:m.away,kickoff:m.kickoff,date:Safe.paris(m.kickoff),code:o.code,label:o.label,o:o.odds,p:p[i],bookKey:'winamax_fr',asOf:g.asOf,marketId:g.id,marketFamily:g.family,marketLine:g.line,marketParticipant:g.participant,est:false,quoteSource:'api',probabilityMethod:'winamax-power-devig'});});});});
 return out.sort(function(a,b){return b.p-a.p||a.o-b.o||a.id.localeCompare(b.id);}).slice(0,RULES.maxPool);}
function same(a,b){return a.matchId===b.matchId||[a.home,a.away].some(function(n){return [b.home,b.away].map(function(s){return s.trim().toLowerCase();}).includes(n.trim().toLowerCase());});}
// Combiné de 2 ou 3 sélections le plus probable dont la cote Winamax totale est dans la fourchette ; à égalité, moins de sélections.
function choose(pool){var best=null;function consider(legs){var odds=legs.reduce(function(x,l){return x*l.o;},1),p=legs.reduce(function(x,l){return x*l.p;},1);
 if(legs.length<RULES.minLegs||odds<RULES.minOdds-1e-9||odds>RULES.maxOdds+1e-9||p+1e-12<RULES.minTicketProbability)return;var sig=legs.map(function(l){return l.id;}).sort().join('|');
 if(!best||p>best.p+1e-12||Math.abs(p-best.p)<1e-12&&(legs.length<best.legs.length||legs.length===best.legs.length&&sig<best.signature))best={legs:clone(legs),odds:odds,p:p,signature:sig};}
 (function walk(start,legs){consider(legs);if(legs.length>=RULES.maxLegs)return;
  for(var i=start;i<pool.length;i++){if(legs.some(function(l){return same(l,pool[i]);}))continue;walk(i+1,legs.concat([pool[i]]));}})(0,[]);return best;}
function build(doc,now){var day=Safe.paris(now),pool=doc&&doc.status==='ok'&&doc.bookKey==='winamax_fr'?candidates(doc.matches,now,day):[];return {day:day,ticket:choose(pool),candidates:pool.length,source:doc?{status:doc.status,updatedAt:doc.updatedAt,partial:!!doc.partial,matches:(doc.matches||[]).length}:null};}
function append(journal,built,now){var out=clone(journal||{records:[]});out.records=out.records||[];var id=RULES.version+'|'+built.day+'|football';
 if(out.records.some(function(r){return r.id===id||r.day===built.day&&r.method==='combi_sur';}))return out;var t=built.ticket;if(t&&!Paper.verified(t,now))return out;
 out.records.push({id:id,day:built.day,method:'combi_sur',sport:'football',version:RULES.version,createdAt:new Date(now).toISOString(),mode:'paper',unitStake:t?1:0,simulatedStake:t?RULES.stake:0,currency:'EUR',status:t?'pending':'no_pick',minOdds:RULES.minOdds,maxOdds:RULES.maxOdds,odds:t?t.odds:null,probability:t?t.p:null,legs:t?clone(t.legs):[],executionVerified:false,sourceSnapshots:built.source?[clone(built.source)]:[]});return out;}
function forDay(journal,day){return (journal&&journal.records||[]).find(function(r){return r.day===day&&r.method==='combi_sur';})||null;}
function stats(journal){return Paper.stats((journal&&journal.records||[]).filter(function(r){return r.method==='combi_sur';}),{});}
function esc(x){return String(x==null?'':x).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
function price(v){return Number.isFinite(v)?v.toFixed(2).replace('.',','):'—';}
function range(r){return r.minOdds?price(r.minOdds)+' à '+price(r.maxOdds):'1,50 à 2,20';}
function hour(k){return new Date(k).toLocaleString('fr-FR',{timeZone:'Europe/Paris',hour:'2-digit',minute:'2-digit'});}
function render(journal,day,now){var r=forDay(journal,day),s=stats(journal),head='<div class="eyebrow">Combiné très sûr du jour</div><h2>2 à 3 victoires très sûres · cote Winamax '+(r?range(r):range(RULES))+'</h2>';
 var bilan=s.count?'<p class="status">Bilan : '+s.won+' gagné(s) / '+s.lost+' perdu(s) · réussite '+Math.round(100*s.won/s.count)+' %'+(s.pending?' · '+s.pending+' en attente':'')+'.</p>':'<p class="status">Nouveau ticket : pas encore de bilan.</p>';
 if(!journal)return head+'<p class="status">Journal Combiné très sûr indisponible pour le moment.</p>';
 if(!r)return head+'<p class="status">Pas encore de Combiné très sûr pour ce jour. Il est créé à la collecte Winamax du matin.</p>'+bilan;
 if(r.status==='no_pick')return head+'<p class="status">Pas assez de victoires très sûres dans la fourchette '+range(r)+' parmi les cotes Winamax relevées ce jour-là.</p>'+bilan;
 var st={pending:'En attente',won:'Gagné',lost:'Perdu',void:'Annulé'}[r.status]||r.status;
 var now0=now===undefined?Date.now():now,started=r.legs.some(function(l){return Date.parse(l.kickoff)<=now0;});
 return head+'<ul class="tres-sur-legs">'+r.legs.map(function(l){return '<li><b>'+esc(l.home)+' – '+esc(l.away)+'</b> · '+esc(hour(l.kickoff))+'<br>'+esc(l.label)+' · cote Winamax <b>'+price(l.o)+'</b> · '+Math.round(100*l.p)+' %</li>';}).join('')+'</ul>'+
  '<p><b>Cote totale Winamax : '+price(r.odds)+'</b> · chance estimée '+Math.round(100*r.probability)+' % · '+esc(st)+'</p>'+
  '<p class="status">Cotes relevées directement chez Winamax le '+esc(new Date(r.legs[0].asOf||r.createdAt).toLocaleString('fr-FR',{timeZone:'Europe/Paris',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}))+' (pas de moyenne ni d’estimation). Vérifie la cote avant de miser'+(started?'':' : si elle est passée sous '+price(r.minOdds||1.50)+', le ticket ne vaut plus le coup')+'.</p>'+bilan;}
return {rules:clone(RULES),candidates:candidates,choose:choose,build:build,append:append,settle:Paper.settle,forDay:forDay,stats:stats,render:render};
});
