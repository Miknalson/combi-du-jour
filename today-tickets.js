/* Tickets du jour + bilan, en haut de l'écran Analyse.
   Lecture seule : affiche les tickets fictifs déjà figés par les tâches automatiques
   (data/tres-sur-tests.json, data/paper-tests-v2.json, data/safe-but-tests.json, data/combi23-tests.json, data/algo-mix-tests.json, data/reel-tests.json, data/simu-tests.json, data/basket-tennis-tests.json). Ne recalcule rien. */
(function(){
'use strict';
var box=document.getElementById('todayTickets'),bilan=document.getElementById('todayBilan');
var view=document.body.dataset.ticketView||'today';
if(!box&&!bilan&&!document.getElementById('ticketsHistory'))return;
// Lien d'alerte (?ticket=…) ou ancre (#…) : ouvrir la section repliée qui contient la cible.
function reveal(el){while(el&&(el=el.parentElement)){if(el.tagName==='DETAILS')el.open=true;}}
function revealHash(){var id=decodeURIComponent(location.hash.slice(1));if(id)reveal(document.getElementById(id));}
if(new URLSearchParams(location.search).has('ticket'))reveal(document.getElementById('ticketArea'));
revealHash();window.addEventListener('hashchange',revealHash);
var WINAMAX='https://www.winamax.fr/paris-sportifs';
var SPORTS={football:'Foot',basket:'Basket',tennis:'Tennis',rugby_xv:'Rugby XV',rugby_xiii:'Rugby XIII',football_us:'Foot US',mixed:'Mix',hockey:'Hockey',volley:'Volley'};
var KINDS={
  tres_sur_context:{name:'Très sûr · contexte (test)',range:'simple · 90 % estimés minimum · fictif',tone:'k-sur'},
  safe_context:{name:'Safe · contexte (test)',range:'simple · cote 1,50 à 2 · fictif',tone:'k-safe'},
  algo_context:{name:'Algo · contexte (test)',range:'2 matchs · cote 2 à 3 · fictif',tone:'k-algo'},
  safe_sport:{name:'Safe sportif (test)',range:'scores antérieurs · simple · cote 1,50 à 2 · fictif',tone:'k-safe'},
  algo_sport:{name:'Algo sportif (test)',range:'scores antérieurs · 2 matchs · cote 2 à 3 · fictif',tone:'k-algo'},
  reel:{name:'Réel',range:'le plus sûr · cote Winamax 1,50 à 3 · 60 % mini',tone:'k-reel'},
  combi_sur:{name:'Combiné très sûr',range:'2 à 3 victoires à 70 % · cote 1,50 à 2,20 · à jouer à part du Réel',tone:'k-sur'},
  tres_sur_bas:{name:'Très sûr 1,20',range:'cote 1,20 à 1,35',tone:'k-sur'},
  tres_sur:{name:'Très sûr',range:'cote 1,50 à 1,70',tone:'k-sur'},
  safe:{name:'Safe',range:'cote 1,50 à 2,00',tone:'k-safe'},
  btts:{name:'BTTS Oui',range:'2 à 3 matchs · cote 1,50 à 2,30',tone:'k-but'},
  safe_but:{name:'Safe but (ancien)',range:'buts · cote 1,50 à 2,00',tone:'k-but'},
  combi23:{name:'Combiné 2 à 3',range:'victoires · cote 2 à 3',tone:'k-c23'},
  algo_mix:{name:'Algo',range:'victoires + buts · cote 3 à 5',tone:'k-algo'},
  basket:{name:'Basket',range:'victoires NBA Winamax · cote 1,50 à 2,20',tone:'k-sur'},
  tennis:{name:'Tennis',range:'victoires Winamax · cote 1,50 à 2,20',tone:'k-sur'},
  simu:{name:'Simulation',range:'ta simulation personnelle · tes réglages',tone:'k-simu'},
  algo:{name:'Algo victoires (ancien)',range:'victoires seules · cote 3 à 5',tone:'k-algo'}
};
var ORDER=['tres_sur_context','safe_context','algo_context','safe_sport','algo_sport','reel','combi_sur','tres_sur','tres_sur_bas','safe','btts','safe_but','combi23','simu','basket','tennis','algo','algo_mix'];
// Tickets retirés : plus créés ni affichés (Algo victoires + buts, 0 gagné sur 4, retiré le 29/11/2026 à la demande de Nano ; Combiné 2 à 3, retiré le même jour).
var RETIRED=['algo_mix','combi23'];
var STATUS={won:['Gagné','st-won'],lost:['Perdu','st-lost'],pending:['En attente','st-wait'],void:['Annulé','st-void']};
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
function num(x,d){return Number(x).toFixed(d==null?2:d).replace('.',',');}
function parisDay(t){return new Intl.DateTimeFormat('en-CA',{timeZone:'Europe/Paris',year:'numeric',month:'2-digit',day:'2-digit'}).format(t);}
function hour(iso){var t=Date.parse(iso);return Number.isFinite(t)?new Intl.DateTimeFormat('fr-FR',{timeZone:'Europe/Paris',hour:'2-digit',minute:'2-digit'}).format(t).replace(':','h'):'—';}
function shortDay(iso){var t=Date.parse(iso);return Number.isFinite(t)?new Intl.DateTimeFormat('fr-FR',{timeZone:'Europe/Paris',weekday:'short',day:'numeric',month:'short'}).format(t):'';}
function longDay(day){return new Intl.DateTimeFormat('fr-FR',{timeZone:'UTC',weekday:'long',day:'numeric',month:'long'}).format(new Date(day+'T12:00:00Z'));}
function manual(){try{return JSON.parse(localStorage.getItem('cdj.paperResults')||'{}')||{};}catch(e){return {};}}
function outcome(r,m){
  var o={status:r.status,odds:r.odds};
  if(window.PaperTests&&PaperTests.outcome){try{o=PaperTests.outcome(r,m);}catch(e){}}
  return o.status==='pending'?quickOutcome(r)||o:o;
}
// Règlement immédiat à l'écran dès qu'un score final est connu (même jour) : un pari perdu suffit pour perdre le ticket,
// toutes les sélections gagnées et terminées pour le gagner. Le journal publié est réglé de la même façon par les tâches automatiques.
function quickOutcome(r){
  if(!r.legs||!r.legs.length||r.legs.some(function(l){return l.sport&&l.sport!=='football';}))return null;
  var past=r.day<parisDay(new Date()),lost=false,all=true;
  r.legs.forEach(function(l){var m=findMatch(l),s=legScore(l);var done=s&&s.final&&m&&(past||m.completed===true||m.scoreStatus==='final');
    if(done&&s.ok===false)lost=true;else if(!(done&&s.ok===true))all=false;});
  return lost?{status:'lost',odds:r.odds,source:'live'}:all?{status:'won',odds:r.odds,source:'live'}:null;
}
function load(file){return fetch(file,{cache:'no-store'}).then(function(r){return r.ok?r.json():null;}).catch(function(){return null;});}

// Scores réels : lus dans data/days/<jour>.json (mêmes fichiers que le réglage des tickets).
var SCORES={},NEWS=null,POLICY=null;
function findMatch(l){var list=SCORES[l.date||String(l.kickoff).slice(0,10)]||[];var all=Object.keys(SCORES).reduce(function(a,k){return a.concat(SCORES[k]);},[]);
 function key(s){return String(s||'').trim().toLowerCase();}
 return (list.length?list:all).concat(all).find(function(m){return Date.parse(m.kickoff)===Date.parse(l.kickoff)&&(m.id===l.matchId||key(m.home)===key(l.home)&&key(m.away)===key(l.away));})||null;}
function legScore(l){var m=findMatch(l);if(!m||!/^\d+\s*-\s*\d+$/.test(String(m.score||'')))return null;
 var s=m.score.split('-').map(Number),h=s[0],a=s[1],ok=null,code=String(l.code||'');
 if(code==='1')ok=h>a;else if(code==='2')ok=a>h;else if(code==='X')ok=h===a;else if(code==='1X')ok=h>=a;else if(code==='X2')ok=a>=h;else if(code==='12')ok=h!==a;
 else if(code==='BTTS_Y')ok=h>0&&a>0;else if(code==='BTTS_N')ok=h===0||a===0;
 else if(/^H[12][+-]\d+(\.\d+)?$/.test(code)){var L=Number(code.slice(2));ok=code[1]==='1'?h+L>a:a+L>h;}
 else if(/^[OU]\d+(\.\d+)?$/.test(code))ok=code[0]==='O'?h+a>Number(code.slice(1)):h+a<Number(code.slice(1));
 else if(l.marketFamily==='totals'&&Number.isFinite(Number(l.marketLine))){var side=code.split('|').pop();ok=side==='over'?h+a>l.marketLine:side==='under'?h+a<l.marketLine:null;}
 else if(window.SimuPerso&&(/^CS\d+-\d+$/.test(code)||code.indexOf('&')>-1)){var r=SimuPerso.make({},{}).settleCode(code,h,a);ok=r===null?null:!!r;}
 return {text:h+'-'+a,ok:ok,final:m.scoreStatus!=='live'};}
function scoreBadge(l){if(l.result)return '<span class="tt-score '+(l.result==='won'?'sc-ok':l.result==='lost'?'sc-ko':'')+'">'+(l.result==='won'?'✓':l.result==='lost'?'✗':'annulé')+'</span>';var s=legScore(l);if(!s){var m=findMatch(l);return m&&window.LiveScores?LiveScores.badge(m):'';}return '<span class="tt-score '+(s.ok===true?'sc-ok':s.ok===false?'sc-ko':'')+'">'+esc(s.text)+(s.ok===true?' ✓':s.ok===false?' ✗':'')+'</span>';}
// « J'ai joué ce ticket » : enregistre CE ticket (et pas une simulation) dans le suivi de l'appareil (cdj.bets).
var BY_ID={};
function bets(){try{return JSON.parse(localStorage.getItem('cdj.bets')||'[]')||[];}catch(e){return [];}}
function playForm(r){BY_ID[r.id]=r;if(r.played)return '<p class="tt-played">✓ Tu as joué cette simulation (Tableau de bord).</p>';
 if(bets().some(function(b){return b.refId===r.id;}))return '<p class="tt-played">✓ Enregistré dans ton suivi (Tableau de bord).</p>';
 return '<details class="tt-play"><summary>J’ai joué ce ticket chez Winamax</summary><form data-play="'+esc(r.id)+'">'+
  '<label>Cote jouée<input name="o" inputmode="decimal" required value="'+num(r.odds)+'"></label>'+
  '<label>Mise (€)<input name="s" inputmode="decimal" required></label>'+
  '<button type="submit" class="btn small">Enregistrer dans mon suivi</button></form></details>';}
document.addEventListener('submit',function(e){var f=e.target.closest&&e.target.closest('form[data-play]');if(!f)return;e.preventDefault();
 var r=BY_ID[f.dataset.play],o=parseFloat(f.o.value.replace(',','.')),st=parseFloat(f.s.value.replace(',','.'));if(!r||!(o>1)||!(st>0))return;
 var list=bets();if(list.some(function(b){return b.refId===r.id;}))return;
 list.push({id:'b'+Date.now().toString(36),createdAt:new Date().toISOString(),source:'ticket-'+r.method,refId:r.id,
  legs:r.legs.map(function(l){return {matchId:l.matchId,date:l.date,league:l.league,home:l.home,away:l.away,kickoff:l.kickoff,code:l.code,label:l.label,o:l.o,p:l.p,est:!!l.est,bookKey:l.bookKey,marketFamily:l.marketFamily,marketLine:l.marketLine};}),
  odds:+o.toFixed(2),stake:+st.toFixed(2),estProb:+Number(r.probability).toFixed(4),manual:null});
 try{localStorage.setItem('cdj.bets',JSON.stringify(list));f.closest('details').outerHTML='<p class="tt-played">✓ Enregistré dans ton suivi (Tableau de bord).</p>';}catch(err){}
});
function card(r,res,today){
  var k=KINDS[r.method]||{name:r.method,range:'',tone:''};
  if(view==='today'&&r.modelId==='sports-context-v2')k=Object.assign({},k,{name:{tres_sur_context:'Très sûr',safe_context:'Safe',algo_context:'Algo'}[r.method]||k.name,range:'Football · '+(r.legs.length===1?'simple':r.legs.length+' matchs')});if(r.method==='safe'&&r.sport==='football'&&r.version==='safe-multi-v3')k=Object.assign({},k,{range:'cote 1,70 à 2,00'});var st=STATUS[res.status]||STATUS.pending;
  var sport=r.method==='safe'&&r.sport!=='football'?' · '+(SPORTS[r.sport]||r.sport):'';
  var legs=r.legs.map(function(l){
    var d=parisDay(new Date(Date.parse(l.kickoff)));
    return '<li><span class="tt-time"><b>'+esc(hour(l.kickoff))+'</b>'+(d!==today?'<small>'+esc(shortDay(l.kickoff))+'</small>':'')+'</span>'+
      '<span class="tt-match"><span class="tt-teams">'+esc(l.home)+' – '+esc(l.away)+'</span><span class="tt-pick">'+esc(l.label)+' '+scoreBadge(l)+'</span>'+(window.MatchContext?MatchContext.forLeg(l):'')+'</span>'+
      '<span class="tt-odd mono">'+(l.est?'≈':'')+num(l.o)+'</span></li>';
  }).join('');
  var asOf=r.legs.map(function(l){return Date.parse(l.asOf);}).filter(Number.isFinite).sort()[0];
  return '<article class="tt-card '+k.tone+'">'+
    '<header class="tt-head"><div><span class="tt-kind">'+esc(k.name+sport)+'</span><span class="tt-range">'+esc(k.range)+'</span></div><span class="tt-status '+st[1]+'">'+st[0]+'</span></header>'+
    '<div class="tt-figs"><div><span class="tt-lab">'+((r.method==='safe_but'||r.method==='simu')&&r.legs.some(function(l){return l.est;})?'Cote estimée':'Cote Winamax')+'</span><span class="tt-big mono">'+num(r.odds)+'</span></div>'+
    '<div><span class="tt-lab">'+((r.modelId==='sports-goals-v1'||r.modelId==='sports-context-v2')?'Probabilité sportive':'Chance estimée')+'</span><span class="tt-mid mono">'+Math.round(100*r.probability)+' %</span></div>'+
    '<div><span class="tt-lab">Mise fictive</span><span class="tt-mid mono">'+esc(r.simulatedStake)+' €</span></div></div>'+
    '<ul class="tt-legs">'+legs+'</ul>'+
    ((r.modelId==='sports-goals-v1'||r.modelId==='sports-context-v2')?'<p class="tt-foot">Observation sportive : mise fictive uniquement. Aucun pari réel.</p>':r.method==='simu'&&r.legs.some(function(l){return l.est;})?'<p class="tt-foot">Les cotes avec ≈ sont estimées : notre source ne donne pas les handicaps Winamax. Vérifie la cote dans l’appli Winamax avant de jouer.</p>':r.method==='safe_but'&&r.legs.some(function(l){return l.est;})?'<p class="tt-foot">Cote moyenne du marché moins 5 % : notre source ne donne pas les cotes de buts Winamax. Vérifie la cote dans l’appli Winamax.</p>':asOf?'<p class="tt-foot">Cotes Winamax relevées à '+esc(hour(new Date(asOf).toISOString()))+'. Vérifie-les dans l’appli avant de jouer.</p>':'')+
    (r.modelId==='sports-context-v2'&&window.MatchContext?'<p class="tt-foot">Contexte figé ayant guidé ce ticket :</p>'+r.legs.map(function(l,i){if(!l.contextSnapshot)return '';var c=Object.assign({},l.contextSnapshot,{id:'frozen-'+r.id.replace(/[^a-zA-Z0-9]/g,'-')+'-'+i});return MatchContext.render(c);}).join(''):'')+
    (res.status==='pending'&&r.method!=='safe_sport'&&r.method!=='algo_sport'&&r.modelId!=='sports-context-v2'?playForm(r):'')+
    '</article>';
}

// Filtre actu (data/news-checks.json) : matchs vérifiés par l'IA avant de figer les tickets, et ceux écartés.
function newsBlock(day){var d=NEWS&&NEWS.days&&NEWS.days[day];if(!d)return '';
  var all=Object.keys(d.checks||{}).map(function(k){return d.checks[k];}),bad=all.filter(function(c){return c.verdict==='douteux'||c.verdict==='non_verifie'&&(c.tries||1)>=2;});
  if(!all.length&&d.status==='off')return '<p class="tt-empty tt-news">Filtre IA arrêté ce jour-là : actu non vérifiée, aucun match écarté.</p>';
  if(!all.length)return d.status==='error'?'<p class="tt-empty tt-news">Vérification de l’actu par l’IA indisponible ce jour-là : aucun match écarté.</p>':'';
  function host(u){try{return new URL(u).hostname.replace(/^www\./,'');}catch(e){return '';}}
  return '<section class="tt-news"><h3>Actu de dernière minute</h3><p class="tt-empty">L’IA a lu les nouvelles de '+all.length+' match'+(all.length>1?'s':'')+' avant de faire les tickets. '+
    (bad.length?bad.length+' écarté'+(bad.length>1?'s':'')+' :':'Aucun match douteux.')+'</p>'+
    (bad.length?'<ul>'+bad.map(function(c){return '<li><b>'+esc(c.home)+' – '+esc(c.away)+'</b> <small>'+esc(hour(c.kickoff))+'</small><br>'+esc((c.verdict==='non_verifie'?'Non vérifié, écarté par prudence. ':'')+(c.reason||'Actu défavorable'))+((c.absents||[]).length?'<br><small>Absents : '+esc(c.absents.join(', '))+'</small>':'')+
      ((c.sources||[]).length?' <small>('+c.sources.map(function(u){var h=host(u);return h?'<a href="'+esc(u)+'" target="_blank" rel="noopener">'+esc(h)+'</a>':'';}).filter(Boolean).join(', ')+')</small>':'')+'</li>';}).join('')+'</ul>':'')+
    '<p class="tt-foot">Simple filtre : l’IA ne prédit pas le score, elle retire les matchs avec des absents importants, une équipe B, un report possible, ou qu’elle n’a pas pu vérifier.</p></section>';}

var nextTicketRefresh=null;
function renderToday(records,m){
  if(!box)return;
  if(nextTicketRefresh)clearTimeout(nextTicketRefresh);
  var today=parisDay(new Date()),now=Date.now();
  var LEGACY=(POLICY&&POLICY.legacyMethods)||[];
  records=records.filter(function(r){return r.day===today&&(r.sport!=='football'||r.modelId===(POLICY&&POLICY.activeModel||'sports-context-v2')||(!r.modelId&&LEGACY.indexOf(r.method)>=0));});
  var retained=records.filter(function(r){return r.status!=='no_pick'&&r.legs&&r.legs.length;});
  var upcoming=retained.filter(function(r){return outcome(r,m).status==='pending'&&r.legs.every(function(l){return Date.parse(l.kickoff)>now;});})
    .sort(function(a,b){return ORDER.indexOf(a.method)-ORDER.indexOf(b.method);});
  var closed=retained.length-upcoming.length;
  var next=upcoming.reduce(function(t,r){return Math.min(t,...r.legs.map(function(l){return Date.parse(l.kickoff);}));},Infinity);
  if(Number.isFinite(next))nextTicketRefresh=setTimeout(function(){renderToday(records,m);},Math.max(1,next-now+50));
  var head='<div class="tt-title"><h2>À venir</h2><span class="tt-date">'+esc(longDay(today))+'</span></div>';
  var footNo=records.some(function(r){return r.modelId==='sports-context-v2'&&r.status==='no_pick';})&&!retained.some(function(r){return r.sport==='football';});
  box.innerHTML=head+(upcoming.length?'<div class="tt-grid">'+upcoming.map(function(r){return card(r,outcome(r,m),today);}).join('')+'</div>':'<div class="empty ticket-empty"><h3>Aucun ticket retenu à venir</h3><p>'+ (closed?'Les tickets de ce jour ont déjà commencé ou sont terminés.':'Les prochaines sélections apparaîtront après une collecte admissible.')+'</p></div>')+
    (footNo?'<p class="ticket-abstention">Aucun ticket football retenu aujourd’hui. <a href="./#contextualStudy">Voir les raisons dans Analyse</a>.</p>':'')+
    (closed?'<p class="ticket-abstention">'+closed+' ticket'+(closed>1?'s':'')+' commencé'+(closed>1?'s':'')+' ou terminé'+(closed>1?'s':'')+' · <a href="historique.html">Voir dans Historique</a>.</p>':'');
}

function renderBilan(records,m){
  if(!bilan)return;
  function money(x,d){return (x>0?'+':x<0?'−':'')+num(Math.abs(x),d)+' €';}
  function rate(r){var n=r.won+r.lost;return n?Math.round(100*r.won/n)+' %':'—';}
  function roi(r){return r.staked?(r.net>=0?'+':'−')+num(Math.abs(100*r.net/r.staked),1)+' %':'—';}
  function tone(x){return x>0?'bl-won':x<0?'bl-lost':'';}
  // Réussite attendue = moyenne des chances estimées des tickets réglés (23/12/2026, demande de Nano) :
  // un ticket de plusieurs matchs est fait pour passer moins souvent, on le compte donc à part des tickets d'un seul match.
  function blank(){return {won:0,lost:0,wait:0,net:0,staked:0,exp:0,nExp:0};}
  function addTo(t,x,o){var stake=Number(x.simulatedStake)||0,p=Number(x.probability);
    if(o.status==='won'){t.won++;t.staked+=stake;t.net+=stake*((Number(o.odds)||x.odds)-1);}
    else if(o.status==='lost'){t.lost++;t.staked+=stake;t.net-=stake;}
    else if(o.status==='pending')t.wait++;
    if((o.status==='won'||o.status==='lost')&&p>0&&p<1){t.exp+=p;t.nExp++;}}
  function expRate(r){return r.nExp?Math.round(100*r.exp/r.nExp)+' %':'—';}
  var single=blank(),multi=blank();
  var rows=ORDER.filter(function(k){return records.some(function(r){return r.method===k;});}).map(function(k){
    var r=blank();r.k=k;
    records.filter(function(x){return x.method===k&&x.status!=='no_pick';}).forEach(function(x){
      var o=outcome(x,m),g=x.legs&&x.legs.length>1?multi:single;
      [r,g].forEach(function(t){addTo(t,x,o);});
    });
    return r;
  });
  var tot=rows.reduce(function(a,r){['won','lost','wait','net','staked'].forEach(function(f){a[f]+=r[f];});return a;},{won:0,lost:0,wait:0,net:0,staked:0});
  var full=!!document.getElementById('ticketsHistory');
  var settled=records.filter(function(r){return r.status!=='no_pick'&&r.legs&&r.legs.length;}).map(function(r){return {r:r,o:outcome(r,m)};})
    .filter(function(x){return x.o.status==='won'||x.o.status==='lost';})
    .sort(function(a,b){return b.r.day.localeCompare(a.r.day)||ORDER.indexOf(a.r.method)-ORDER.indexOf(b.r.method);}).slice(0,8);
  bilan.innerHTML='<div class="tt-title"><h2>Bilan</h2><span class="tt-date">Mises fictives placées automatiquement</span></div>'+
    '<div class="bl-kpis"><div><span class="mono bl-won">'+tot.won+'</span><small>gagnés</small></div><div><span class="mono bl-lost">'+tot.lost+'</span><small>perdus</small></div><div><span class="mono">'+rate(tot)+'</span><small>réussite</small></div><div><span class="mono '+tone(tot.net)+'">'+money(tot.net,0)+'</span><small>net fictif</small></div></div>'+
    '<div class="bl-split">'+[['1 match',single,'Très sûr, Safe, Réel, Tennis…'],['Combinés',multi,'2 matchs ou plus : faits pour passer moins souvent']].map(function(g){var r=g[1];
      return '<article class="bl-group"><strong>'+g[0]+'</strong><small>'+g[2]+'</small>'+
      '<dl><div><dt>Gagné</dt><dd class="mono">'+r.won+' / '+(r.won+r.lost)+'</dd></div>'+
      '<div><dt>Net fictif</dt><dd class="mono '+tone(r.net)+'">'+money(r.net,0)+'</dd></div>'+
      '<div><dt>Réussite</dt><dd class="mono">'+rate(r)+'</dd></div>'+
      '<div><dt>Attendue</dt><dd class="mono">'+expRate(r)+'</dd></div></dl></article>';}).join('')+'</div>'+
    '<p class="tt-empty">« Attendue » = moyenne des chances annoncées par l’appli pour ces tickets. Si la réussite est proche de l’attendue, les probabilités sont justes ; un petit écart sur peu de tickets reste normal.</p>'+
    '<div class="bl-types">'+rows.map(function(r){return '<article class="bl-type '+KINDS[r.k].tone+'"><strong>'+esc(KINDS[r.k].name)+'</strong>'+
      '<dl><div><dt>Gagné</dt><dd class="mono">'+r.won+' fois sur '+(r.won+r.lost)+(r.wait?' <small>· '+r.wait+' en cours</small>':'')+'</dd></div>'+
      '<div><dt>Réussite</dt><dd class="mono">'+rate(r)+'</dd></div>'+
      '<div><dt>Attendue</dt><dd class="mono">'+expRate(r)+'</dd></div>'+
      '<div><dt>Total misé</dt><dd class="mono">'+num(r.staked,0)+' €</dd></div>'+
      '<div><dt>Net fictif</dt><dd class="mono '+tone(r.net)+'">'+money(r.net)+'</dd></div>'+
      '<div><dt>Rentabilité</dt><dd class="mono '+tone(r.net)+'">'+roi(r)+'</dd></div></dl></article>';}).join('')+'</div>'+
    '<p class="tt-empty">Chaque ticket est joué tout seul avec de l’argent fictif (Très sûr 100 €, Safe 100 €, BTTS Oui 100 €, ancien Safe but 100 €, Combiné 2 à 3 50 €, Algo 50 €, Simulation 50 €), puis réglé avec le score final. Rentabilité = gain net ÷ total misé. Aucun pari réel.</p>'+
    (!full&&settled.length?'<h3 class="bl-sub">Derniers résultats</h3><ul class="bl-last">'+settled.map(function(x){var st=STATUS[x.o.status];return '<li><span class="mono">'+esc(x.r.day.slice(8)+'/'+x.r.day.slice(5,7))+'</span><span>'+esc(KINDS[x.r.method].name)+' · cote '+num(x.r.odds)+'</span><span class="tt-status '+st[1]+'">'+st[0]+'</span></li>';}).join('')+'</ul>':'')+
    (full?'':'<a class="bl-more" href="historique.html">Tout l’historique →</a>');
  if(full)renderHistory(records,m,money);
}

function renderHistory(records,m,money){
  var el=document.getElementById('ticketsHistory');
  var list=records.filter(function(r){return r.status!=='no_pick'&&r.legs&&r.legs.length;})
    .sort(function(a,b){return b.day.localeCompare(a.day)||ORDER.indexOf(a.method)-ORDER.indexOf(b.method);});
  var filter=el.dataset.filter||'all';
  el.innerHTML='<div class="tt-title"><h2>Historique</h2><span class="tt-date">'+list.length+' tickets</span></div>'+
    '<div class="hist-filter" role="group" aria-label="Filtrer">'+[['all','Tous']].concat(ORDER.filter(function(k){return records.some(function(r){return r.method===k;});}).map(function(k){return [k,KINDS[k].name];})).map(function(f){return '<button type="button" data-hist="'+f[0]+'" aria-pressed="'+(filter===f[0])+'">'+esc(f[1])+'</button>';}).join('')+'</div>'+
    '<ul class="hist-list">'+list.filter(function(r){return filter==='all'||r.method===filter;}).map(function(r){
      var o=outcome(r,m),st=STATUS[o.status]||STATUS.pending,stake=Number(r.simulatedStake)||0;
      var gain=o.status==='won'?stake*((Number(o.odds)||r.odds)-1):o.status==='lost'?-stake:null;
      return '<li class="'+KINDS[r.method].tone+'"><div class="hist-top"><span class="mono">'+esc(r.day.slice(8)+'/'+r.day.slice(5,7))+'</span><strong>'+esc(KINDS[r.method].name)+'</strong><span class="mono">cote '+num(r.odds)+' · '+stake+' €</span><span class="tt-status '+st[1]+'">'+st[0]+(gain!==null?' '+money(gain):'')+'</span></div>'+
        '<ul class="hist-legs">'+r.legs.map(function(l){return '<li>'+esc(hour(l.kickoff)+' '+l.home+' – '+l.away+' : '+l.label+' ('+(l.est?'≈':'')+num(l.o)+')')+' '+scoreBadge(l)+'</li>';}).join('')+'</ul>'+(o.status==='pending'&&r.method!=='safe_sport'&&r.method!=='algo_sport'&&r.modelId!=='sports-context-v2'?playForm(r):'')+'</li>';
    }).join('')+'</ul>';
  el.onclick=function(e){var b=e.target.closest('[data-hist]');if(!b)return;el.dataset.filter=b.dataset.hist;renderHistory(records,m,money);};
}

// « Mes vrais paris » : les paris enregistrés avec « J'ai joué ce ticket » (cdj.bets, sur cet appareil), à part des mises fictives.
// Mise et cote réellement obtenues chez Winamax ; réglés avec les mêmes scores (bet-results.js) que le Tableau de bord.
function renderReal(){var el=document.getElementById('realBets');if(!el)return;var list=bets();
 function money(x){return (x>0?'+':x<0?'−':'')+num(Math.abs(x))+' €';}
 var all=Object.keys(SCORES).reduce(function(a,k){return a.concat(SCORES[k]);},[]),now=Date.now(),t={n:0,won:0,lost:0,wait:0,staked:0,net:0};
 var rows=list.slice().sort(function(a,b){return String(b.createdAt).localeCompare(String(a.createdAt));}).map(function(b){
  var st=window.BetResults?BetResults.betState(b,all,now):(b.manual||'wait');t.n++;
  if(st==='won'){t.won++;t.staked+=b.stake;t.net+=b.stake*(b.odds-1);}else if(st==='lost'){t.lost++;t.staked+=b.stake;t.net-=b.stake;}else if(st!=='void')t.wait++;
  var k=String(b.source||'').indexOf('ticket-')===0&&KINDS[b.source.slice(7)]?KINDS[b.source.slice(7)].name:'Perso',s=STATUS[st==='wait'?'pending':st]||STATUS.pending;
  return '<li><div class="hist-top"><span class="mono">'+esc(shortDay((b.legs[0]||{}).kickoff||b.createdAt))+'</span><strong>'+esc(k)+'</strong><span class="mono">'+num(b.stake)+' € à '+num(b.odds)+'</span><span class="tt-status '+s[1]+'">'+s[0]+(st==='won'?' '+money(b.stake*(b.odds-1)):st==='lost'?' '+money(-b.stake):'')+'</span></div>'+
   '<ul class="hist-legs">'+(b.legs||[]).map(function(l){return '<li>'+esc(l.home+' – '+l.away+' : '+l.label)+' '+scoreBadge(l)+'</li>';}).join('')+'</ul></li>';}).slice(0,10);
 el.innerHTML='<div class="tt-title"><h2>Mes vrais paris</h2><span class="tt-date">argent réel · séparé des mises fictives</span></div>'+
  (t.n?'<p class="status"><b class="'+(t.net>0?'bl-won':t.net<0?'bl-lost':'')+'">'+money(t.net)+'</b> sur '+num(t.staked)+' € misés · '+t.won+' gagné(s), '+t.lost+' perdu(s)'+(t.wait?', '+t.wait+' en attente':'')+(t.won+t.lost?' · réussite '+Math.round(100*t.won/(t.won+t.lost))+' %':'')+'</p><ul class="hist-list">'+rows.join('')+'</ul>':
   '<p class="tt-empty">Aucun vrai pari enregistré. Après avoir misé chez Winamax, touche « J’ai joué ce ticket » sur le ticket et entre ta mise et la cote obtenue.</p>')+
  '<p class="tt-foot">Enregistrés sur cet appareil seulement. Détail, corrections et sauvegarde : <a href="tableau.html">Tableau de bord</a>.</p>';}
document.addEventListener('submit',function(e){if(e.target.closest&&e.target.closest('form[data-play]'))setTimeout(renderReal,0);});

// Ticket « Simulation » = la simulation personnelle que l'appli propose sur CET appareil, avec ses réglages (demandé par Nano le 28/11/2026).
// Même calcul et même enregistrement (cdj.proposals) que l'écran Analyse : figé dès que le premier match commence.
// Sans simulation enregistrée sur l'appareil, le ticket Simulation automatique (data/simu-tests.json) reste affiché.
function persoSimu(){if(view==='today'||!window.SimuPerso)return Promise.resolve([]);
 if(view==='history')return Promise.resolve([]);
 var today=parisDay(new Date()),settings=SimuPerso.loadSettings();
 return Promise.all([load('data/days/'+today+'.json'),load('data/sports/football.json')]).then(function(v){
  try{var days={};if(v[0]&&Array.isArray(v[0].matches))days[today]=v[0];var merged=UefaCalendar.mergeDays(days,v[1],Date.now());
   var dm=merged[today]&&merged[today].matches;if(dm&&dm.length&&!SimuPerso.proposals()[today]){var c=SimuPerso.make(settings,SimuPerso.excluded()).bestCombos(dm,1,true)[0];if(c)SimuPerso.saveProposal(today,c,settings);}}catch(e){}
  var props=SimuPerso.proposals(),out={};
  Object.keys(props).sort().map(function(d){var pr=props[d];
   if(!/^\d{4}-\d{2}-\d{2}$/.test(d)||!pr||!Array.isArray(pr.legs)||!pr.legs.length||!pr.createdAt||!pr.legs.every(function(l){return Date.parse(pr.createdAt)<Date.parse(l.kickoff);}))return null;
   return {id:'perso|'+d,day:d,method:'simu',sport:'football',perso:true,status:'pending',odds:pr.odds,probability:pr.prob,simulatedStake:50,
    legs:pr.legs.map(function(l){return {matchId:l.matchId,kickoff:l.kickoff,date:parisDay(new Date(Date.parse(l.kickoff))),home:l.home,away:l.away,league:l.league,code:l.code,label:l.label,o:l.o,p:l.p,est:!!l.est,sport:'football'};})};}).filter(Boolean).forEach(function(r){out[r.day]=r;});
  // Priorité à la simulation que Nano a ajoutée à son ticket et jouée (Tableau de bord, « SIMULATION ») :
  // c'est celle qui lui a été proposée ce jour-là, même si l'écran Analyse l'a recalculée ensuite avec des cotes plus récentes.
  bets().filter(function(b){return b&&b.source==='algo'&&Array.isArray(b.legs)&&b.legs.length;}).sort(function(a,b){return String(a.createdAt).localeCompare(String(b.createdAt));}).forEach(function(b){
   var first=b.legs.map(function(l){return Date.parse(l.kickoff);}).filter(Number.isFinite).sort()[0];if(!Number.isFinite(first))return;var d=parisDay(new Date(first));
   if(out[d]&&out[d].played)return;
   out[d]={id:'perso|'+d,day:d,method:'simu',sport:'football',perso:true,played:true,status:'pending',odds:b.odds,probability:b.estProb,simulatedStake:50,
    legs:b.legs.map(function(l){return {matchId:l.matchId,kickoff:l.kickoff,date:l.date||parisDay(new Date(Date.parse(l.kickoff))),home:l.home,away:l.away,league:l.league,code:l.code,label:l.label,o:l.o,p:l.p,est:!!l.est,sport:'football'};})};});
  return Object.keys(out).sort().map(function(d){return out[d];});});}
// Anciennes simulations enregistrées sans le nom des équipes : complété avec les matchs du jour.
function fillNames(records){records.forEach(function(r){if(!r.perso)return;r.legs.forEach(function(l){if(l.home)return;var m=(SCORES[l.date]||[]).concat(SCORES[r.day]||[]).find(function(x){return x.id===l.matchId;});if(m){l.home=m.home;l.away=m.away;l.league=m.league;}else{l.home='?';l.away='?';}});});}

Promise.all([persoSimu(),load('data/tres-sur-tests.json'),load('data/paper-tests-v2.json'),load('data/safe-but-tests.json'),load('data/news-checks.json'),load('data/combi23-tests.json'),load('data/algo-mix-tests.json'),load('data/reel-tests.json'),load('data/simu-tests.json'),load('data/tres-sur-bas-tests.json'),load('data/combi-sur-tests.json'),load('data/basket-tennis-tests.json'),load('data/sports-paper-v1.json'),load('data/contextual-paper-v2.json'),load('data/football-model-policy.json'),load('data/sport-results.json')]).then(function(v){
  var sr=v.pop();if(sr&&window.BetResults&&BetResults.setSportResults)BetResults.setSportResults(sr);
  var perso=v.shift();NEWS=v[3];POLICY=v[13];
  var records=[].concat(v[0]&&v[0].records||[],v[1]&&v[1].records||[],v[2]&&v[2].records||[],v[4]&&v[4].records||[],v[5]&&v[5].records||[],v[6]&&v[6].records||[],v[7]&&v[7].records||[],v[8]&&v[8].records||[],v[9]&&v[9].records||[],v[10]&&v[10].records||[],v[11]&&v[11].records||[],v[12]&&v[12].records||[]).filter(function(r){return KINDS[r.method]&&(view==='history'||RETIRED.indexOf(r.method)<0)&&(!window.SportCatalog||!SportCatalog.isShown||r.sport==='mixed'||SportCatalog.isShown(r.sport));});
  if(perso.length)records=records.filter(function(r){return r.method!=='simu';}).concat(perso);
  var m=manual();
  if(!records.length){if(box)box.innerHTML='<div class="tt-title"><h2>Tickets du jour</h2></div><p class="tt-empty">Tickets indisponibles pour le moment. Réessaie après actualisation.</p>';if(bilan)bilan.innerHTML='<p>Aucun ticket enregistré dans les journaux disponibles.</p>';var archive=document.getElementById('ticketsHistory');if(archive)archive.textContent='Aucun ticket disponible dans les journaux.';renderReal();return;}
  var days={};records.filter(function(r){return view!=='today'||r.day===parisDay(new Date());}).forEach(function(r){if(r.status!=='no_pick')(r.legs||[]).forEach(function(l){days[l.date||String(l.kickoff).slice(0,10)]=1;days[r.day]=1;});});
  if(view!=='today')bets().forEach(function(b){(b.legs||[]).forEach(function(l){days[l.date||String(l.kickoff).slice(0,10)]=1;});});
  Promise.all(Object.keys(days).map(function(d){return load('data/days/'+d+'.json').then(function(doc){SCORES[d]=doc&&doc.matches||[];});})).then(function(){fillNames(records);document.addEventListener('matchcontextready',function(){renderToday(records,m);});renderToday(records,m);renderBilan(records,m);renderReal();
    // Scores en direct : les cartes et le bilan se mettent à jour pendant les matchs, sans recharger.
    if(window.LiveScores)LiveScores.watch(function(){return Object.keys(SCORES).reduce(function(a,k){return a.concat(SCORES[k]);},[]);},function(){renderToday(records,m);renderBilan(records,m);renderReal();});});
});
})();

