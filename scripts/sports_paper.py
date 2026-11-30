#!/usr/bin/env python3
"""Safe/Algo sportifs : journal prospectif séparé, aucune action chez un bookmaker."""
import argparse
import hashlib
import itertools
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from sports_probability import SportsState, probabilities, VERSION, LEAGUES

RULES = dict(version='sports-paper-v1', model=VERSION, mode='paper', realMoneyEnabled=False,
             haircut=.03, minimumEdge=.05, quoteMaxMinutes=60,
             safe=dict(minOdds=1.5,maxOdds=2.,minProbability=.60,legs=1,stake=100),
             algo=dict(minOdds=2.,maxOdds=3.,minProbability=.50,legs=2,stake=50))
PARIS=ZoneInfo('Europe/Paris')

def stamp(s):
    try: return datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(timezone.utc) if ('Z' in s or re.search(r'[+-]\d\d:\d\d$',s)) else None
    except (ValueError,TypeError,AttributeError): return None

def read(p,default=None):
    try: return json.loads(p.read_text())
    except FileNotFoundError: return default

def write(p,d):
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')

def digest(d): return hashlib.sha256(json.dumps(d,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def final(m):
    return bool(re.fullmatch(r'\d+\s*-\s*\d+',str(m.get('score',''))) and m.get('completed') is not False and m.get('scoreStatus')!='live' and m.get('scoreScope','regulation')=='regulation')

def history(root, now):
    day=now.astimezone(PARIS).date();by={};conflicts=set()
    for path in sorted((root/'data/days').glob('*.json')):
        for m in read(path,{}).get('matches',[]):
            t=stamp(m.get('kickoff'));league=m.get('league')
            if m.get('scoreUpdatedAt') and (stamp(m['scoreUpdatedAt']) is None or stamp(m['scoreUpdatedAt'])>now): continue
            if not t or t.astimezone(PARIS).date()>=day or league not in LEAGUES or not final(m) or not m.get('home') or not m.get('away'): continue
            key=(league,m['home'],m['away'],t.isoformat());score=m['score'].replace(' ','')
            if key in by and by[key]['score'].replace(' ','')!=score: conflicts.add(key)
            by[key]=m
    return [by[k] for k in sorted(by) if k not in conflicts],len(conflicts)

def state_from(matches):
    state=SportsState()
    for m in sorted(matches,key=lambda m:m['kickoff']):
        h,a=map(int,m['score'].split('-'));day=stamp(m['kickoff']).astimezone(PARIS).date().toordinal()
        state.update(m['league'],m['home'],m['away'],day,h,a)
    return state

def fresh(value,now):
    t=stamp(value)
    return t is not None and 0<=(now-t).total_seconds()<=RULES['quoteMaxMinutes']*60

def market_probs(prices):
    lo,hi=0.,1.
    while sum((1/o)**hi for o in prices)>1 and hi<1024:hi*=2
    for _ in range(80):
        k=(lo+hi)/2
        if sum((1/o)**k for o in prices)>1: lo=k
        else: hi=k
    q=[(1/o)**((lo+hi)/2) for o in prices];return [v/sum(q) for v in q]

def observe(docs,state,report,now):
    by={};day=now.astimezone(PARIS).date()
    for doc in docs:
        if not doc or doc.get('status')!='ok' or doc.get('bookKey')!='winamax_fr':continue
        for m in doc.get('matches',[]):
            kickoff=stamp(m.get('kickoff'))
            if not kickoff or kickoff<=now or kickoff.astimezone(PARIS).date()!=day or m.get('sport')!='football' or m.get('bookKey')!='winamax_fr' or m.get('est') or m.get('quoteSource') in ('estimate','user') or m.get('score') or not fresh(m.get('asOf'),now):continue
            for g in m.get('markets',[]):
                if g.get('family')!='h2h' or g.get('bookKey')!='winamax_fr' or g.get('est') or g.get('quoteSource') in ('estimate','user') or not fresh(g.get('asOf'),now):continue
                os=g.get('outcomes',[])
                if len(os)!=3 or {o.get('code') for o in os}!={'1','X','2'}:continue
                prices=[next(o['odds'] for o in os if o['code']==c) for c in ['1','X','2']]
                if any(type(o) not in (int,float) or not math.isfinite(o) or o<=1 for o in prices):continue
                key=(m['home'],m['away'],kickoff.isoformat());coverage=state.coverage(m.get('league'),m['home'],m['away'],day.toordinal())
                p=None
                if not coverage['reasons']:p=probabilities(state.lambdas(m['league'],m['home'],m['away'],day.toordinal()),report['parameters']['rho'],report['parameters']['theta'])
                row=dict(matchId=m['id'],sport='football',league=m.get('league'),home=m['home'],away=m['away'],kickoff=m['kickoff'],date=str(day),asOf=g['asOf'],bookKey='winamax_fr',coverage=coverage,
                         prices=prices,marketProbabilities=market_probs(prices),probabilities=p,modelId=VERSION)
                if key not in by or stamp(row['asOf'])>stamp(by[key]['asOf']):by[key]=row
    return list(by.values())

def choose(observations,method):
    r=RULES[method];pool=[]
    for m in observations:
        if m['probabilities'] is None:continue
        for i in [0,2]:
            p=m['probabilities'][i];o=m['prices'][i];guarded=max(0,p-RULES['haircut'])
            if p<(.60 if method=='safe' else .55) or not 1.1<=o<=3 or guarded*o-1<RULES['minimumEdge']:continue
            pool.append(dict(matchId=m['matchId'],sport='football',league=m['league'],home=m['home'],away=m['away'],kickoff=m['kickoff'],date=m['date'],asOf=m['asOf'],bookKey='winamax_fr',est=False,quoteSource='api',code='1' if i==0 else '2',label='Victoire '+m['home' if i==0 else 'away'],o=o,p=p,guardedProbability=guarded,edge=guarded*o-1,marketProbability=m['marketProbabilities'][i],probabilityMethod=VERSION))
    best=None
    for legs in itertools.combinations(pool,r['legs']):
        teams=[t.strip().lower() for l in legs for t in (l['home'],l['away'])]
        if len(set(teams))!=len(teams):continue
        odds=math.prod(l['o'] for l in legs);p=math.prod(l['p'] for l in legs);guarded=math.prod(l['guardedProbability'] for l in legs)
        if not r['minOdds']<=odds<=r['maxOdds'] or p<r['minProbability'] or guarded*odds-1<RULES['minimumEdge']:continue
        rank=(guarded*odds-1,p)
        if best is None or rank>best[0]:best=(rank,dict(legs=list(legs),odds=odds,probability=p,guardedProbability=guarded,edge=guarded*odds-1))
    return best[1] if best else None

def append(journal,observations,now,report_hash,history_hash):
    import copy
    j=copy.deepcopy(journal);day=str(now.astimezone(PARIS).date())
    for method in ['safe','algo']:
        id=RULES['version']+'|'+day+'|'+method
        if any(r['id']==id for r in j['records']):continue
        t=choose(observations,method)
        if t and not all(stamp(l['kickoff'])>now and fresh(l['asOf'],now) for l in t['legs']):continue
        # Aucune cote fraîche = on réessaie à la collecte suivante, pas de faux no_pick.
        if not observations:continue
        j['records'].append(dict(id=id,day=day,method=method+'_sport',sport='football',version=RULES['version'],modelId=VERSION,createdAt=now.isoformat(),mode='paper',realMoneyEnabled=False,executionVerified=False,unitStake=1 if t else 0,simulatedStake=RULES[method]['stake'] if t else 0,currency='EUR',status='pending' if t else 'no_pick',odds=t['odds'] if t else None,probability=t['probability'] if t else None,legs=t['legs'] if t else [],guardedProbability=t['guardedProbability'] if t else None,edge=t['edge'] if t else None,reportHash=report_hash,historyHash=history_hash,reason=None if t else 'Historique sportif insuffisant ou aucun avantage prudent admissible'))
    return j

def settle(records,matches,now):
    for r in records:
        if r['status']!='pending':continue
        outcomes=[]
        for l in r['legs']:
            ms=[m for m in matches if m.get('id')==l['matchId'] and stamp(m.get('kickoff'))==stamp(l['kickoff']) and final(m) and stamp(m['kickoff'])<now and (stamp(m['kickoff']).astimezone(PARIS).date()<now.astimezone(PARIS).date() or m.get('completed') is True or m.get('scoreStatus')=='final')]
            scores={m['score'].replace(' ','') for m in ms}
            if len(scores)!=1:outcomes.append(None);continue
            h,a=map(int,next(iter(scores)).split('-'));outcomes.append(h>a if l['code']=='1' else a>h)
        if False in outcomes or outcomes and all(v is True for v in outcomes):
            r['status']='lost' if False in outcomes else 'won';r['settledAt']=now.isoformat();r['resultSource']='application-football-score'
    return records

def main(root,now):
    report=read(root/'data/sports-model-report.json')
    if not report or report.get('modelId')!=VERSION or report.get('oddsAreModelInputs') is not False:raise ValueError('Rapport sportif absent ou incompatible')
    path=root/'data/sports-paper-v1.json'
    code_hashes={p:hashlib.sha256((Path(__file__).parent/p).read_bytes()).hexdigest() for p in ['sports_probability.py','sports_paper.py']}
    frozen=dict(rules=RULES,reportHash=digest(report),codeHashes=code_hashes)
    journal=read(path,dict(schemaVersion=1,manifest=dict(frozen,startedAt=now.isoformat()),records=[]))
    if any(journal['manifest'].get(k)!=v for k,v in frozen.items()):
        scores=[m for p in sorted((root/'data/days').glob('*.json')) for m in read(p,{}).get('matches',[])]
        settle(journal['records'],scores,now);write(path,journal)
        write(root/'data/sports-model-current.json',dict(modelId=VERSION,mode='paper',realMoneyEnabled=False,status='suspended',asOf=now.isoformat(),historyMatches=0,observations=[],reason='Modèle ou règles modifiés : nouvelle version du journal requise. Résultats en attente réglés, aucune nouvelle proposition.'))
        return
    hs,conflicts=history(root,now);state=state_from(hs)
    docs=[read(root/'data/sports'/f) for f in ['football.json','football-goals.json']]
    observations=observe(docs,state,report,now)
    journal=append(journal,observations,now,digest(report),digest(hs))
    scores=[m for p in sorted((root/'data/days').glob('*.json')) for m in read(p,{}).get('matches',[])]
    settle(journal['records'],scores,now)
    write(path,journal)
    write(root/'data/sports-model-current.json',dict(modelId=VERSION,mode='paper',realMoneyEnabled=False,asOf=now.isoformat(),historyMatches=len(hs),conflictingMatches=conflicts,historyCutoff=str(now.astimezone(PARIS).date()),reportHash=digest(report),observations=observations))
    print(f'Modèle sportif fictif : {len(hs)} scores antérieurs, {len(observations)} rencontres cotées ; aucun ordre réel.')

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);a.add_argument('--now');args=a.parse_args();now=stamp(args.now) if args.now else datetime.now(timezone.utc)
    if now is None:raise ValueError('Heure invalide')
    main(args.root,now)
