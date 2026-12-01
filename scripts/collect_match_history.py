#!/usr/bin/env python3
"""Historique public ESPN mis en cache ; aucun crédit bookmaker ni IA supplémentaire."""
import argparse,copy,json,math,urllib.request
from pathlib import Path
from datetime import datetime,timezone
from update_scores import LEAGUES,final_event,same_team
from match_context import targets,local_history,save_contexts,read,PARIS,core
from sports_paper import stamp

def fetch(url):
    req=urllib.request.Request(url,headers={'User-Agent':'Combi-du-jour contextual history','Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=15) as r:return json.load(r)

def normalized_events(payload,source_url,now):
    rows=[];reverse={v:k for k,v in LEAGUES.items()}
    for event in payload.get('events',[]):
        e=copy.deepcopy(event)
        comps=e.get('competitions',[])
        if len(comps)!=1:continue
        for c in comps[0].get('competitors',[]):
            value=c.get('score');value=value.get('value') if isinstance(value,dict) else value
            if type(value) in (float,int) and math.isfinite(value) and value>=0 and value==int(value):c['score']=str(int(value))
        f=final_event(e)
        if not f or stamp(f['kickoff'])>=now:continue
        slug=e.get('league',{}).get('slug','')
        if any(s in slug for s in ['friendly','testimonial']):continue
        rows.append(dict(id=e.get('id'),home=f['names']['home'][0],away=f['names']['away'][0],aliases=f['names'],kickoff=f['kickoff'],league=reverse.get(slug,slug or 'Compétition non précisée'),score=f['score'],neutral=bool(comps[0].get('neutralSite')),source='ESPN',sourceUrl='https://www.espn.com/soccer/match/_/gameId/'+str(e.get('id','')),observedAt=now.isoformat(),availabilityKnown=True))
    return rows

def domestic_league(focus,allmatches):
    if focus['league'] in LEAGUES and not LEAGUES[focus['league']].startswith('uefa.'):return focus['league']
    found=[]
    for m in allmatches:
        l=m.get('league','')
        if l not in LEAGUES or LEAGUES[l].startswith('uefa.'):continue
        if any(same_team(focus['name'],[m.get(s,'')],l) for s in ['home','away']):found.append(l)
    return found[0] if found and len(set(found))==1 else None

def collect(root,now,network=False,max_requests=12):
    path=root/'data/match-history.json';cache=read(path,dict(schemaVersion=1,catalogs={},teams={},budget={},failures={}))
    today=str(now.astimezone(PARIS).date());season=now.year if now.month>=7 else now.year-1
    budget=cache['budget'] if cache.get('budget',{}).get('day')==today else dict(day=today,requests=0)
    used=0;failures=[]
    def request(url):
        nonlocal used
        if not network or used>=max_requests or budget['requests']>=40:return None
        fail=cache.get('failures',{}).get(url);at=stamp(fail.get('at')) if fail else None
        if at and 0<=(now-at).total_seconds()<3600:return None
        used+=1;budget['requests']+=1
        try:return fetch(url)
        except Exception as exc:
            entry=dict(at=now.isoformat(),url=url,error=type(exc).__name__);failures.append(entry);cache.setdefault('failures',{})[url]=entry;return None
    ms=[m for p in (root/'data/days').glob('*.json') for m in read(p,{'matches':[]})['matches']]
    focus=[]
    for m in targets(root,now):
        for name in [m['home'],m['away']]:
            x=dict(name=name,league=m['league']);l=domestic_league(x,ms)
            if l and (l,core(name)) not in [(a,core(b)) for a,b in focus]:focus.append((l,name))
    for league,name in focus:
        cat=cache['catalogs'].get(league);at=stamp(cat.get('fetchedAt')) if cat else None
        if not at or not 0<=(now-at).total_seconds()<7*86400:
            u='https://site.api.espn.com/apis/site/v2/sports/soccer/'+LEAGUES[league]+'/teams?limit=100'
            p=request(u)
            if p:
                teams=[]
                for sport in p.get('sports',[]):
                    for l in sport.get('leagues',[]):
                        for item in l.get('teams',[]):
                            t=item.get('team',{});id=str(t.get('id',''))
                            if id.isdigit():teams.append(dict(id=id,names=[t.get(k,'') for k in ['displayName','shortDisplayName','name','location']]))
                cat=dict(fetchedAt=now.isoformat(),teams=teams,sourceUrl=u);cache['catalogs'][league]=cat
        if not cat:continue
        ids={t['id'] for t in cat['teams'] if same_team(name,t['names'],league)}
        if len(ids)!=1:continue
        id=next(iter(ids));k=str(season)+'|'+id;entry=cache['teams'].get(k);at=stamp(entry.get('fetchedAt')) if entry else None
        if at and 0<=(now-at).total_seconds()<12*3600:continue
        u='https://site.api.espn.com/apis/site/v2/sports/soccer/all/teams/'+id+'/schedule?season='+str(season)
        p=request(u)
        # Vérifier aussi l'identité renvoyée par le calendrier, pas seulement l'identifiant demandé.
        t=p.get('team',{}) if p else {}
        if p and str(t.get('id'))==id and same_team(name,[t.get(x,'') for x in ['displayName','name','location']],league):
            cache['teams'][k]=dict(fetchedAt=now.isoformat(),name=name,league=league,sourceUrl=u,records=normalized_events(p,u,now))
    cache.update(updatedAt=now.isoformat(),budget=budget,lastRun=dict(requests=used,failures=failures,networkEnabled=network))
    path.write_text(json.dumps(cache,ensure_ascii=False,indent=2)+'\n')
    matches=local_history(root,now)
    for x in cache['teams'].values():
        if stamp(x.get('fetchedAt')) and stamp(x['fetchedAt'])<=now:matches.extend(x['records'])
    out=save_contexts(root,matches,now)
    print(f'Fiches contextuelles : {len(out["entries"])} rencontres, {used} requêtes ESPN publiques, aucun appel de cotes ou IA supplémentaire.')
    return out

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);a.add_argument('--fetch',action='store_true');a.add_argument('--max-requests',type=int,default=12);args=a.parse_args();collect(args.root,datetime.now(timezone.utc),args.fetch,max(0,min(args.max_requests,20)))
