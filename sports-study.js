/* Recherche sportive séparée : aucun formulaire de mise, aucune activation réelle. */
(function(){
'use strict';var el=document.getElementById('sportsStudy');if(!el)return;
var esc=function(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});};
var pct=function(x){return Number.isFinite(x)?(x*100).toFixed(1).replace('.',',')+' %':'—';};
function get(p){return fetch(p,{cache:'no-store'}).then(function(r){if(!r.ok)throw Error('indisponible');return r.json();});}
Promise.all([get('data/sports-model-report.json'),get('data/sports-model-current.json')]).then(function(v){
 var r=v[0],c=v[1];if(r.modelId!=='sports-goals-v1'||!r.test||r.mode!=='paper')throw Error('rapport incompatible');
 var rows=['safe','algo'].map(function(k){var s=r.rules[k];return '<tr><td>'+esc(k==='safe'?'Safe sportif, simple':'Algo sportif, double')+'</td><td>'+s.wins+'/'+s.tickets+'</td><td>'+pct(s.roi)+'</td><td>'+(s.roi95?s.roi95.map(pct).join(' à '):'—')+'</td><td>'+s.drawdownUnits.toFixed(2)+' u</td></tr>';}).join('');
 var obs=c.observations||[],covered=obs.filter(function(m){return m.probabilities;});
 el.innerHTML='<h2>Ancien modèle sportif · comparaison conservée</h2><p>Référence conservée séparément ; les nouveaux tickets football utilisent la section contextuelle ci-dessus. Les scores antérieurs alimentent les probabilités. Les cotes Winamax servent uniquement à comparer le prix : ce ne sont pas les entrées du modèle. Aucun pari réel ni rentabilité démontrée.</p>'+
 (c.status==='suspended'?'<p>'+esc(c.reason)+'</p>':'')+'<p>'+esc(c.historyMatches)+' scores antérieurs disponibles dans l’application ; '+covered.length+'/'+obs.length+' rencontres avec cotes fraîches et historique suffisant. '+(!obs.length?'Aucune cote Winamax admissible de moins de 60 minutes : aucun nouveau ticket.':'')+'</p>'+
 '<details><summary>Étude chronologique et comparaison Winamax</summary><p>Apprentissage '+esc(r.periods.train.start)+' à '+esc(r.periods.train.end)+' ; validation jusqu’au '+esc(r.periods.validation.end)+' ; test '+esc(r.periods.test.start)+' à '+esc(r.periods.test.end)+'. Cette période avait déjà été explorée : ce n’est pas un nouveau test indépendant.</p>'+
 '<p>Perte logarithmique sur '+r.test.sports.matches+' matchs (plus bas = meilleur) : modèle sportif '+r.test.sports.logLoss.toFixed(4)+', marché '+r.test.market.logLoss.toFixed(4)+'.</p>'+
 '<div class="tbl-wrap"><table><thead><tr><th>Règle</th><th>Gagnés / tickets</th><th>ROI fictif</th><th>Intervalle 95 %</th><th>Pire baisse</th></tr></thead><tbody>'+rows+'</tbody></table></div>'+
 '<p>Ces rendements utilisent des moyennes d’ouverture historiques, pas des cotes Winamax exécutées. Le nouveau suivi Winamax est prospectif et séparé des anciens historiques. Une baisse de 3 points de probabilité est une hypothèse de prudence, pas un intervalle de confiance.</p>'+
 (obs.length?'<div class="tbl-wrap"><table><thead><tr><th>Match</th><th>Probabilités sportives 1 / N / 2</th><th>Marché hors marge 1 / N / 2</th><th>Cotes Winamax 1 / N / 2</th></tr></thead><tbody>'+obs.map(function(m){return '<tr><td>'+esc(m.home+' – '+m.away)+'</td><td>'+esc(m.probabilities?m.probabilities.map(pct).join(' / '):m.coverage.reasons.join(' ; '))+'</td><td>'+m.marketProbabilities.map(pct).join(' / ')+'</td><td>'+m.prices.map(function(o){return o.toFixed(2);}).join(' / ')+'</td></tr>';}).join('')+'</tbody></table></div>':'')+
 '<p><a href="data/sports-model-report.json">Rapport sportif</a> · <a href="data/sports-paper-v1.json">Journal fictif séparé</a></p></details>';
}).catch(function(){el.textContent='Étude sportive indisponible : aucun nouveau conseil ni pari réel.';});
})();
