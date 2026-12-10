/* Bouton d'arrêt / réactivation du filtre IA (OpenAI), demandé par Nano le 29/11 et remis en vue le 10/12/2026.
   Ouvre le workflow GitHub (aucune clé dans la page) ; l'état est lu sur main pour être à jour sans attendre Pages. */
(function(){
  var REPO='https://github.com/Miknalson/combi-du-jour/actions/workflows/';
  function fmt(at){try{return new Date(at).toLocaleString('fr-FR',{timeZone:'Europe/Paris',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'});}catch(e){return '';}}
  function render(box,on,at){
    box.innerHTML='<a class="mc-btn" target="_blank" rel="noopener"></a><span class="mc-help"></span>';
    var b=box.firstChild,t=box.lastChild;
    b.href=REPO+(on?'filtre-ia-off.yml':'filtre-ia-on.yml');
    b.textContent=on?'⏸ Arrêter le filtre IA':'▶ Réactiver le filtre IA';
    t.textContent='Filtre IA (actu des matchs par OpenAI) : '+(on?'ACTIF':'ARRÊTÉ, aucun crédit OpenAI dépensé')+(at?' depuis le '+fmt(at):'')+'. Sur GitHub, touche deux fois « Run workflow » ; l’état change ici en 1 à 5 min.';
  }
  function get(u){return fetch(u,{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json();});}
  function init(){
    var boxes=document.querySelectorAll('[data-ai-toggle]');if(!boxes.length)return;
    boxes.forEach(function(b){render(b,true,null);b.lastChild.textContent='Filtre IA : état en cours de lecture…';});
    get('https://raw.githubusercontent.com/Miknalson/combi-du-jour/main/data/ai-filter.json?t='+Date.now())
      .catch(function(){return get('data/ai-filter.json');})
      .then(function(d){boxes.forEach(function(b){render(b,d.enabled!==false,d.updatedAt);});})
      .catch(function(){boxes.forEach(function(b){render(b,true,null);});});
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();
