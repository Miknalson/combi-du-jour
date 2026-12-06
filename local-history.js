/* Archives de cet appareil, lecture seule. Aucun scénario recalculé après coup. */
(function(){
'use strict';var el=document.getElementById('localProposals');if(!el)return;
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
function read(){try{return JSON.parse(localStorage.getItem('cdj.proposals')||'{}')||{};}catch(e){return {};}}
var data=read(),days=Object.keys(data).filter(function(d){return /^\d{4}-\d{2}-\d{2}$/.test(d)&&data[d]&&Array.isArray(data[d].legs);}).sort().reverse();
if(!days.length){el.textContent='Aucune simulation personnelle enregistrée sur cet appareil.';return;}
el.innerHTML='<p>Archives de cet appareil uniquement. Les enregistrements sans preuve d’antériorité au match restent signalés ; aucune simulation n’est recalculée.</p><ul class="hist-list">'+days.map(function(day){var p=data[day],at=Date.parse(p.createdAt),before=Number.isFinite(at)&&p.legs.length&&p.legs.every(function(l){return at<Date.parse(l.kickoff);});return '<li><div class="hist-top"><b>'+esc(day)+'</b><span>'+esc(before?'Enregistrée avant match':'Antériorité non vérifiable')+'</span><span>Cote '+(Number.isFinite(p.odds)?p.odds.toFixed(2).replace('.',','):'inconnue')+'</span></div><ul class="hist-legs">'+p.legs.map(function(l){return '<li>'+esc((l.home&&l.away?l.home+' – '+l.away:l.matchId||'Rencontre non précisée')+' : '+(l.label||l.code||''))+'</li>';}).join('')+'</ul></li>';}).join('')+'</ul>';
})();
