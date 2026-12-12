// Tâches quotidiennes faites par OpenAI dans GitHub Actions (demande de Nano, 12/12/2026), à la place des
// tâches planifiées Claude « Scores de la nuit », « Mise à jour des cotes » et « Contrôle de la collecte ».
//   node scripts/openai_tasks.cjs fallback <sortie de update_odds.py>  → cotes 1N2 des ligues non tarifées (recherche web OpenAI)
//   node scripts/openai_tasks.cjs scores                               → scores finaux manquants des 3 derniers jours (recherche web OpenAI)
//   node scripts/openai_tasks.cjs check                                → contrôle de la collecte, alerte ntfy si panne (sans IA)
//   node scripts/openai_tasks.cjs plan                                 → ce qu'il reste à faire aujourd'hui (pour le workflow)
// Règle d'or : une réponse de l'IA qui ne passe pas les contrôles est ignorée. Mieux vaut un score vide qu'un faux score.
const fs=require('node:fs'),path=require('node:path'),{execSync}=require('node:child_process');
const root=process.env.TASKS_ROOT||path.resolve(__dirname,'..');
const now=Number(process.env.TASKS_NOW)||Date.now();
const daysDir=path.join(root,'data/days'),stateFile=path.join(root,'data/openai-tasks.json');
const MODELS=[...new Set([process.env.TASKS_MODEL,'gpt-5.5','gpt-5.1','gpt-5'].filter(Boolean))];

function read(f,fallback){try{return JSON.parse(fs.readFileSync(f,'utf8'));}catch(e){return fallback;}}
function paris(t){return new Date(t).toLocaleDateString('sv-SE',{timeZone:'Europe/Paris'});}
function parisHour(t){return Number(new Date(t).toLocaleString('en-GB',{timeZone:'Europe/Paris',hour:'2-digit',hourCycle:'h23'}));}
function parisMinutes(t){const s=new Date(t).toLocaleTimeString('en-GB',{timeZone:'Europe/Paris',hour12:false});const [h,m]=s.split(':').map(Number);return h*60+m;}
function shiftDay(day,n){const d=new Date(day+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10);}
function slug(s){return String(s).normalize('NFKD').replace(/[̀-ͯ]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');}
function saveDay(doc){fs.writeFileSync(path.join(daysDir,doc.date+'.json'),JSON.stringify(doc,null,1)+'\n');}
function loadState(){return read(stateFile,{schemaVersion:1,days:{}});}
function saveState(s){const keep=Object.keys(s.days).sort().slice(-15);s.days=Object.fromEntries(keep.map(k=>[k,s.days[k]]));fs.writeFileSync(stateFile,JSON.stringify(s,null,2)+'\n');}
function mark(key,value){const s=loadState(),d=s.days[paris(now)]=s.days[paris(now)]||{};d[key]=value;saveState(s);}

async function callOpenAI(body){
  const r=await fetch('https://api.openai.com/v1/responses',{method:'POST',signal:AbortSignal.timeout(8*60*1000),
    headers:{'Content-Type':'application/json',Authorization:'Bearer '+process.env.OPENAI_API_KEY},body:JSON.stringify(body)});
  const j=await r.json().catch(()=>({}));
  if(!r.ok){const e=new Error('OpenAI '+r.status+' : '+((j.error&&j.error.message)||'erreur'));e.code=j.error&&j.error.code;e.status=r.status;throw e;}
  return j;
}
// Pose une question avec recherche web et renvoie l'objet JSON trouvé dans la réponse.
async function ask(instructions,input,maxSearches){
  if(process.env.TASKS_FAKE_JSON)return JSON.parse(process.env.TASKS_FAKE_JSON); // tests uniquement
  const body={instructions,input,max_output_tokens:16000,reasoning:{effort:'low'},max_tool_calls:maxSearches,
    tools:[{type:'web_search',search_context_size:'low',user_location:{type:'approximate',country:'FR',timezone:'Europe/Paris'}}]};
  let r,lastErr;
  for(const model of MODELS){
    try{r=await callOpenAI(Object.assign({model},body));break;}
    catch(e){lastErr=e;if(e.code==='model_not_found'||e.status===404||(e.status===400&&/model/i.test(e.message)))continue;throw e;}
  }
  if(!r)throw lastErr;
  const text=(r.output||[]).filter(o=>o.type==='message').flatMap(o=>o.content||[]).filter(c=>c.type==='output_text').map(c=>c.text).join('');
  const a=text.indexOf('{'),b=text.lastIndexOf('}');
  if(a<0||b<a)throw new Error('réponse sans JSON');
  const u=r.usage||{};
  console.log(`OpenAI : ${u.input_tokens||0} jetons lus, ${u.output_tokens||0} écrits, ${(r.output||[]).filter(o=>o.type==='web_search_call').length} recherches.`);
  return JSON.parse(text.slice(a,b+1));
}

// ---------- Scores manquants ----------
const SCORE_RULES=`Tu relèves des scores de football pour une appli de suivi de paris. Réponds en JSON uniquement :
{"scores":[{"id":"<id reçu>","score":"<buts domicile>-<buts extérieur>" ou null,"source":"<URL où tu as lu le score>"}]}
Règles : score final du temps réglementaire (90 minutes + arrêts de jeu), jamais la prolongation ni les tirs au but.
Vérifie que les deux équipes et la date correspondent. Si le match a été reporté, interrompu, n'est pas terminé,
ou si tu n'es pas sûr à 100 %, mets null. Ne devine jamais un score.`;
function missingScores(){
  const today=paris(now),out=[];
  for(let i=-3;i<=0;i++){
    const day=shiftDay(today,i),doc=read(path.join(daysDir,day+'.json'),null);if(!doc)continue;
    for(const m of doc.matches||[]){const k=Date.parse(m.kickoff);if(!m.score&&Number.isFinite(k)&&now-k>2.5*3600000&&now-k<4*86400000)out.push({day,m});}
  }
  return out;
}
async function scores(){
  const todo=missingScores();
  if(!todo.length){console.log('Scores : rien à chercher.');mark('scores',{at:new Date(now).toISOString(),asked:0,added:0});return;}
  let added=0,asked=0;const left=[];
  for(let i=0;i<todo.length;i+=20){
    const chunk=todo.slice(i,i+20);asked+=chunk.length;
    const list=chunk.map(({m})=>({id:m.id,competition:m.league,home:m.home,away:m.away,kickoffUTC:m.kickoff}));
    let res;
    try{res=await ask(SCORE_RULES,'Matchs :\n'+JSON.stringify(list,null,1),Math.min(30,chunk.length*2));}
    catch(e){console.log('Scores : échec OpenAI ('+e.message+'), lot ignoré.');left.push(...chunk.map(c=>c.m.id));continue;}
    const byId=new Map((res.scores||[]).map(s=>[s.id,s]));
    for(const {day,m} of chunk){
      const s=byId.get(m.id),ok=s&&typeof s.score==='string'&&/^\d{1,2}-\d{1,2}$/.test(s.score.trim())&&typeof s.source==='string'&&/^https?:\/\//.test(s.source);
      if(!ok){left.push(m.id);continue;}
      const doc=read(path.join(daysDir,day+'.json'),null),t=doc.matches.find(x=>x.id===m.id);
      if(!t||t.score)continue;
      t.score=s.score.trim();saveDay(doc);added++;console.log(`  ${day} ${m.home} – ${m.away} : ${t.score} (${s.source})`);
    }
  }
  console.log(`Scores : ${added} ajouté(s) sur ${asked} cherché(s). Restés vides : ${left.length?left.join(', '):'aucun'}.`);
  mark('scores',{at:new Date(now).toISOString(),asked,added,left});
}

// ---------- Cotes des ligues non tarifées par The Odds API ----------
const ODDS_RULES=`Tu relèves des cotes de football 1N2 (décimales) pour une appli. Réponds en JSON uniquement :
{"matches":[{"league":"<code reçu>","home":"<équipe à domicile>","away":"<équipe à l'extérieur>","kickoffUTC":"YYYY-MM-DDTHH:MMZ","o1":n,"oX":n,"o2":n,"source":"<URL où tu as lu les cotes>"}]}
Prends seulement des matchs pas encore commencés dans la fenêtre donnée, avec des cotes réellement lues sur une page
(Winamax de préférence, sinon un comparateur comme oddsportal, flashscore ou betexplorer). Heure de coup d'envoi en UTC.
N'invente rien : un match dont tu n'as pas lu les trois cotes ne doit pas apparaître.`;
async function fallback(logFile){
  const want=new Map();
  const leagues=fs.readFileSync(path.join(root,'scripts/update_odds.py'),'utf8').matchAll(/\('soccer_[^']+', '([A-Z0-9]+)', (?:True|False), '([^']+)'\)/g);
  const byPath=new Map([...leagues].map(m=>[m[2],m[1]]));
  for(const line of fs.readFileSync(logFile,'utf8').split('\n')){const m=line.match(/FALLBACK (\S+)/);if(m&&byPath.has(m[1]))want.set(byPath.get(m[1]),m[1]);}
  const max=Number(process.env.TASKS_FALLBACK_MAX)||12,codes=[...want.keys()].slice(0,max);
  if(!codes.length){console.log('Secours : aucune ligue à compléter.');mark('fallback',{at:new Date(now).toISOString(),leagues:0,added:0});return;}
  const end=new Date(now+10*86400000).toISOString().slice(0,16)+'Z';
  let added=0;
  for(let i=0;i<codes.length;i+=3){
    const group=codes.slice(i,i+3);
    const input=`Fenêtre : de ${new Date(now).toISOString().slice(0,16)}Z à ${end}.\nLigues :\n`+group.map(c=>`- ${c} : https://www.oddsportal.com/football/${want.get(c)}/`).join('\n');
    let res;
    try{res=await ask(ODDS_RULES,input,12);}catch(e){console.log('Secours '+group.join(', ')+' : échec OpenAI ('+e.message+').');continue;}
    for(const x of res.matches||[]){
      const k=Date.parse(x.kickoffUTC),o=[x.o1,x.oX,x.o2].map(Number),over=o.reduce((s,v)=>s+1/v,0);
      if(!group.includes(x.league)||!x.home||!x.away||!Number.isFinite(k)||k<=now+3600000||k>now+10*86400000)continue;
      if(o.some(v=>!(v>=1.02&&v<=40))||over<1.0||over>1.15||!/^https?:\/\//.test(String(x.source||'')))continue;
      const day=paris(k),file=path.join(daysDir,day+'.json'),doc=read(file,{date:day,matches:[]});
      const id=`${x.league.toLowerCase()}-${slug(x.home)}-${slug(x.away)}`;
      // Jamais de doublon : même id, ou même ligue et même heure avec une équipe en commun.
      if(doc.matches.some(m=>m.id===id||(m.league===x.league&&Math.abs(Date.parse(m.kickoff)-k)<3*3600000&&(slug(m.home)===slug(x.home)||slug(m.away)===slug(x.away)))))continue;
      doc.matches.push({id,league:x.league,kickoff:new Date(k).toISOString().slice(0,16)+'Z',home:x.home,away:x.away,o1:o[0],oX:o[1],o2:o[2]});
      doc.matches.sort((a,b)=>a.kickoff<b.kickoff?-1:a.kickoff>b.kickoff?1:0);
      doc.date=day;doc.updatedAt=new Date(now).toISOString().slice(0,19)+'Z';saveDay(doc);added++;
    }
  }
  const dates=fs.readdirSync(daysDir).filter(f=>f.endsWith('.json')).map(f=>f.slice(0,-5)).sort();
  const index=read(path.join(root,'data/index.json'),{});index.dates=dates;fs.writeFileSync(path.join(root,'data/index.json'),JSON.stringify(index,null,1));
  console.log(`Secours : ${added} match(s) ajouté(s) pour ${codes.join(', ')}.`);
  mark('fallback',{at:new Date(now).toISOString(),leagues:codes.length,added});
}

// ---------- Contrôle de la collecte (sans IA) ----------
function git(cmd){try{return execSync('git '+cmd,{cwd:root,encoding:'utf8'});}catch(e){return '';}}
function oddsCommitToday(){
  const today=paris(now);
  return git("log -40 --format=%H%x09%cI%x09%s").split('\n').filter(Boolean).map(l=>l.split('\t'))
    .filter(([,at,s])=>paris(Date.parse(at))===today&&s.startsWith('Cotes du '));
}
async function check(){
  const today=paris(now),reasons=[];
  const log=git("log -40 --format=%cI%x09%s").split('\n').filter(Boolean).map(l=>l.split('\t'));
  const iOdds=log.findIndex(([at,s])=>paris(Date.parse(at))===today&&s.startsWith('Cotes du '));
  if(iOdds<0)reasons.push('pas de relevé « Cotes du '+today+' » aujourd’hui');
  else if(!log.slice(0,iOdds).some(([,s])=>s.startsWith('Cotes Winamax multisports')))reasons.push('le workflow « Cotes Winamax et Safe du jour » n’a rien publié après le relevé');
  const outage=read(path.join(root,'data/outage-status.json'),{});
  if(outage.day!==today)reasons.push('état de la collecte non vérifié aujourd’hui');
  else if(outage.status==='panne')reasons.push(outage.message||'collecte marquée en panne');
  const foot=read(path.join(root,'data/sports/football.json'),{});
  const last=foot.updatedAt?new Date(foot.updatedAt).toLocaleString('fr-FR',{timeZone:'Europe/Paris',dateStyle:'short',timeStyle:'short'}):'inconnu';
  const ok=!reasons.length;
  console.log(ok?'Collecte OK : tickets du jour créés avec des cotes Winamax récentes.':'PANNE : '+reasons.join(' ; ')+'. Dernier relevé Winamax football : '+last+'.');
  const s=loadState(),d=s.days[today]=s.days[today]||{};
  d.check={at:new Date(now).toISOString(),ok,reasons};
  if(!ok&&!d.alerted&&process.env.NTFY_TOPIC){
    try{
      const r=await fetch('https://ntfy.sh/',{method:'POST',headers:{'Content-Type':'application/json'},signal:AbortSignal.timeout(15000),
        body:JSON.stringify({topic:process.env.NTFY_TOPIC,title:'⚠️ PANNE de la collecte Winamax',priority:4,tags:['warning'],
          message:reasons.join(' ; ')+'.\nDernier relevé Winamax football : '+last+'.\nÀ faire : bouton « Lancer la collecte » sur la page Tickets.'})});
      if(r.ok)d.alerted=true;
    }catch(e){console.log('Alerte ntfy non envoyée.');}
  }
  saveState(s);
}

// ---------- Plan du jour (pour le workflow) ----------
function plan(){
  const today=paris(now),st=(loadState().days[today])||{},min=parisMinutes(now),out=[];
  if(!st.scores&&parisHour(now)<12)out.push('scores');
  const commits=oddsCommitToday(),hasOdds=commits.length>0;
  if(!hasOdds&&min>=8*60+40)out.push('odds');
  // Contrôle : 20 min après le relevé (le temps que le workflow des tickets tourne), ou à 11 h au plus tard même sans relevé.
  const oddsAge=hasOdds?now-Date.parse(commits[0][1]):0;
  if(!st.check&&min>=9*60+10&&((hasOdds&&oddsAge>=20*60000)||(!hasOdds&&min>=11*60)))out.push('check');
  console.log(out.join(' '));
}

(async()=>{
  const [mode,arg]=process.argv.slice(2);
  if(mode!=='check'&&mode!=='plan'&&!process.env.OPENAI_API_KEY&&!process.env.TASKS_FAKE_JSON){console.log('Pas de clé OPENAI_API_KEY : tâche '+mode+' sautée.');return;}
  if(mode==='scores')await scores();
  else if(mode==='fallback')await fallback(arg);
  else if(mode==='check')await check();
  else if(mode==='plan')plan();
  else{console.error('Mode inconnu : '+mode);process.exitCode=2;}
})().catch(e=>{console.error(e.message);process.exitCode=1;});
