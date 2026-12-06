/* Tendances de lecture, distinctes des tickets. Aucune action de mise ni recalcul après match. */
(function(root,factory){if(typeof module==='object'&&module.exports)module.exports=factory();else factory().start();})(typeof globalThis!=='undefined'?globalThis:this,function(){
'use strict';
var LABELS={sporting_model:'Modèle sportif',market_only:'Repère Winamax',calendar_only:'Repère des cotes du calendrier',unavailable:'Données insuffisantes'};
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
function pct(x){return Number.isFinite(x)?(100*x).toFixed(1).replace('.',',')+' %':'—';}
function when(t){return Number.isFinite(Date.parse(t))?new Date(t).toLocaleString('fr-FR',{timeZone:'Europe/Paris',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'heure inconnue';}
function form(f,side){if(!f||!f.form||!f.form.matches)return '<p>'+side+' : aucun résultat retrouvé.</p>';var s=f.form,v=f.venueForm;return '<p><b>'+esc(f.name)+'</b> : '+s.wins+' V · '+s.draws+' N · '+s.losses+' D sur '+s.matches+' matchs, '+s.goalsFor+' buts marqués / '+s.goalsAgainst+' encaissés. '+(v&&v.matches?'Dans ce rôle '+(side==='Domicile'?'à domicile':'à l’extérieur')+' : '+v.wins+' V · '+v.draws+' N · '+v.losses+' D sur '+v.matches+'. ':'')+(f.restHours==null?'Repos inconnu.':'Repos connu : '+Math.round(f.restHours)+' h entre coups d’envoi.')+'</p>';}
function card(e){
 var q=e.probabilities||e.marketProbabilities,model=e.source==='sporting_model',quote=e.quote,n=e.news||{},started=!e.prospective;
 var pick=e.pick==='1'?e.home:e.pick==='2'?e.away:e.pick==='X'?'Match nul':'Aucune issue dominante';
 var names={tres_sur_context:'Très sûr',safe_context:'Safe',algo_context:'Algo'};
 return '<article class="trend-card" data-trend-source="'+esc(e.source)+'"><header><span>'+esc(e.league)+' · '+esc(when(e.kickoff))+'</span><span class="trend-source">'+esc(started?'Avant-match non enregistré':LABELS[e.source]||LABELS.unavailable)+'</span></header><h3>'+esc(e.home+' – '+e.away)+'</h3>'+
 (started?'<p>Match commencé : aucune tendance reconstruite après coup.</p>':q?'<p class="trend-pick">'+(model?'Tendance sportive : ':'Favori indiqué par les cotes : ')+'<strong>'+esc(pick)+'</strong></p>'+
 '<p class="trend-note">'+(model?'Estimation du modèle, indépendante des cotes.':'Analyse sportive indisponible : ce repère vient uniquement des cotes, sans validation sportive.')+(e.relativeFavourite?' Le favori relatif reste sous 50 % : les autres issues sont collectivement plus probables.':'')+'</p>'+
 '<div class="trend-probabilities" aria-label="'+(model?'Probabilités sportives':'Répartition implicite des cotes')+'">'+['1','N','2'].map(function(c,i){return '<div><span>'+c+'</span><b>'+pct(q[i])+'</b></div>';}).join('')+'</div>':'<p>Aucune tendance chiffrée : historique et cotes insuffisants.</p>')+
 (!started&&quote?'<p class="trend-note">'+esc(quote.source==='calendar_unverified'?'Cotes du calendrier':quote.label)+' · 1 / N / 2 : '+quote.prices.map(function(o){return Number(o).toFixed(2).replace('.',',');}).join(' / ')+'. '+(quote.asOf?'Relevé du '+esc(when(quote.asOf))+' · '+(quote.fresh?'moins d’une heure lors de l’analyse.':'cote ancienne, impropre à créer un ticket.'):'Bookmaker et heure non vérifiés ; ces cotes ne permettent pas de créer un ticket.')+'</p>':'')+
 '<p class="trend-ticket">'+(e.ticket&&e.ticket.retained?'Retenu dans un ticket fictif : '+e.ticket.records.map(function(r){return esc(names[r.method]||r.method);}).join(', ')+'. <a href="tickets.html">Voir les tickets</a>.':'Hors ticket : cette tendance ne constitue pas un pari retenu.')+'</p>'+
 '<details><summary>Analyse et limites disponibles</summary>'+(!started?form(e.homeForm,'Domicile')+form(e.awayForm,'Extérieur')+'<p>Actualité : '+esc(n.usable?n.verdict+' · '+n.reason:'non vérifiée dans les sources disponibles')+'.</p>':'')+
 ((e.reasons||[]).length?'<ul>'+e.reasons.map(function(r){return '<li>'+esc(r)+'</li>';}).join('')+'</ul>':'')+
 (e.ticket&&e.ticket.reasons&&e.ticket.reasons.length?'<p>Réserves du filtre des tickets, selon le côté joué :</p><ul>'+e.ticket.reasons.map(function(r){return '<li>'+esc(r)+'</li>';}).join('')+'</ul>':'')+
 '<p class="trend-note">Historique retrouvé, potentiellement partiel. xG non collectés ; compositions officielles non confirmées. '+(e.prospective?'Analyse enregistrée le '+esc(when(e.generatedAt))+', avant le coup d’envoi.':'Aucun pronostic avant match enregistré.')+' Aucun pari ni mise ajouté.</p></details></article>';
}
function render(doc,filter,shown){
 if(!doc||doc.schemaVersion!==1||!doc.entries)throw Error('incompatible');
 var entries=Object.values(doc.entries).sort(function(a,b){return a.kickoff.localeCompare(b.kickoff)||a.home.localeCompare(b.home);});filter=filter||{};
 var needle=(filter.query||'').toLocaleLowerCase('fr');var list=entries.filter(function(e){return (!filter.league||e.league===filter.league)&&(!needle||(e.home+' '+e.away+' '+e.league).toLocaleLowerCase('fr').includes(needle));});
 var models=entries.filter(function(e){return e.source==='sporting_model';}).length;
 return '<p class="trend-count">'+entries.length+' matchs du calendrier · '+models+' tendances sportives · '+entries.filter(function(e){return e.source==='market_only'||e.source==='calendar_only';}).length+' repères issus des cotes. Les données manquantes restent signalées.</p>'+
 '<div class="trend-grid">'+list.slice(0,shown||20).map(card).join('')+'</div>'+(!list.length?'<p>Aucun match ne correspond à ce filtre.</p>':'')+
 (list.length>(shown||20)?'<button class="btn ghost small" type="button" data-trend-more>Afficher les matchs suivants ('+(list.length-(shown||20))+')</button>':'');
}
function start(){
 var el=document.getElementById('dailyTrends');if(!el)return;var archive=el.dataset.archive==='true';var day=new Intl.DateTimeFormat('en-CA',{timeZone:'Europe/Paris',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date()),doc=null,shown=20,request=0;
 el.innerHTML='<div class="head"><h2>Tendances de chaque match</h2></div><p>Une tendance indique l’issue estimée la plus probable ; elle peut rester sous 50 %. Les <a href="tickets.html">tickets fictifs retenus</a> appliquent des critères supplémentaires et peuvent rester vides.</p><div class="trend-controls">'+(archive?'<label>Jour<input type="date" data-trend-day value="'+day+'"></label>':'')+'<label>Championnat<select data-trend-league><option value="">Tous</option></select></label><label>Rechercher<input type="search" data-trend-search placeholder="Équipe ou championnat"></label></div><div data-trend-results aria-live="polite">Chargement des tendances…</div>';
 var result=el.querySelector('[data-trend-results]'),league=el.querySelector('[data-trend-league]'),search=el.querySelector('[data-trend-search]');
 function draw(){if(doc)result.innerHTML=render(doc,{league:league.value,query:search.value},shown);}
 function load(day){var id=++request;doc=null;result.textContent='Chargement des tendances…';if(!/^\d{4}-\d{2}-\d{2}$/.test(day)){result.textContent='Choisis une date valide.';return;}fetch('data/trends/'+day+'.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw Error('absent');return r.json();}).then(function(d){if(id!==request)return;if(d.day!==day||d.schemaVersion!==1||!d.entries)throw Error('incompatible');doc=d;shown=20;league.innerHTML='<option value="">Tous</option>'+Array.from(new Set(Object.values(d.entries).map(function(e){return e.league;}))).sort().map(function(l){return '<option value="'+esc(l)+'">'+esc(l)+'</option>';}).join('');draw();}).catch(function(){if(id===request)result.textContent='Aucune tendance enregistrée pour ce jour. La prochaine collecte alimentera les matchs disponibles ; aucun pronostic passé n’est reconstruit.';});}
 var dateInput=el.querySelector('[data-trend-day]');if(dateInput)dateInput.addEventListener('change',function(e){load(e.target.value);});league.addEventListener('change',function(){shown=20;draw();});search.addEventListener('input',function(){shown=20;draw();});el.addEventListener('click',function(e){if(e.target.closest('[data-trend-more]')){shown+=20;draw();}});load(day);
}
return {render:render,card:card,start:start};
});
