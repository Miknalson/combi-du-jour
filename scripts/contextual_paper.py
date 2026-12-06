#!/usr/bin/env python3
"""Tickets contextuels prospectifs : données sportives, prix réel, puis veto sourcé."""
import argparse
import copy
import hashlib
import itertools
import math
from datetime import datetime, timezone
from pathlib import Path
from contextual_probability import ContextState, VERSION, predict
from sports_probability import LEAGUES
from sports_paper import stamp, final, read, write, digest, market_probs, PARIS
import match_context as context

RULES = dict(version='contextual-paper-v2', model=VERSION, mode='paper', realMoneyEnabled=False,
    haircut=.03, minimumEdge=.05, quoteMaxMinutes=60, contextMaxMinutes=60, newsMaxHours=24,
    minimumRestHours=72, minimumRecentMatches=5, minimumVenueMatches=3,
    tres_sur=dict(minOdds=1.2,maxOdds=1.7,minProbability=.90,minLegProbability=.90,legs=1,stake=100),
    safe=dict(minOdds=1.5,maxOdds=2.,minProbability=.60,minLegProbability=.60,legs=1,stake=100),
    algo=dict(minOdds=2.,maxOdds=3.,minProbability=.50,minLegProbability=.55,legs=2,stake=50))
METHODS = ['tres_sur', 'safe', 'algo']
API_SOURCES = (None, 'api', 'oddspapi', 'api-archive')  # flux normalisés historiques, jamais saisies personnelles


def known_history(root, now):
    """Historique acquis maintenant, jamais prétendu disponible lors d'un ancien ticket."""
    out = []
    for r in context.local_history(root, now):
        at = stamp(r.get('observedAt'))
        if r.get('observedAt') and at is None: continue
        r['observedAt'] = (at or now).isoformat(); out.append(r)
    cache = read(root/'data/match-history.json', {})
    for t in cache.get('teams', {}).values():
        at = stamp(t.get('fetchedAt'))
        if at is None or at > now: continue
        for r in t.get('records', []):
            observed = stamp(r.get('observedAt'))
            if observed and observed <= now and final(r): out.append(copy.deepcopy(r))
    return out, cache


def identities(cache):
    aliases = {}
    for league, catalog in cache.get('catalogs', {}).items():
        for t in catalog.get('teams', []):
            for n in t.get('names', []):
                k = context.core(n)
                if len(k) >= 4: aliases.setdefault((league,k), set()).add('espn:'+t['id'])
    def resolve(league, n):
        k = context.core(n); candidates = aliases.get((league,k), set())
        return next(iter(candidates)) if len(candidates) == 1 else None if candidates else k
    return resolve


def sporting_history(matches, resolve, now):
    grouped = {}; day = now.astimezone(PARIS).date(); conflicts = 0
    for m in matches:
        t = stamp(m.get('kickoff')); at = stamp(m.get('observedAt')); league = m.get('league')
        if league not in LEAGUES or not t or t.astimezone(PARIS).date() >= day or not at or at > now or not final(m) or m.get('neutral'): continue
        h, a = resolve(league,m['home']), resolve(league,m['away'])
        if not h or not a or h == a: continue
        grouped.setdefault((league,str(t.astimezone(PARIS).date()),h,a), []).append(dict(m, modelHome=h,modelAway=a))
    out = []
    for rows in grouped.values():
        if len({r['score'].replace(' ','') for r in rows}) != 1 or (max(stamp(r['kickoff']) for r in rows)-min(stamp(r['kickoff']) for r in rows)).total_seconds() > 900:
            conflicts += 1; continue
        rows.sort(key=lambda r:r['observedAt']);out.append(rows[0])
    return sorted(out,key=lambda r:r['kickoff']), conflicts


def make_state(matches):
    s = ContextState()
    for m in matches:
        h,a = map(int,m['score'].split('-'))
        s.update(m['league'],m['modelHome'],m['modelAway'],stamp(m['kickoff']).astimezone(PARIS).date().toordinal(),h,a)
    return s


def fresh(at, now, minutes=60):
    t = stamp(at)
    return t is not None and 0 <= (now-t).total_seconds() <= minutes*60


def contexts_for(root, fixtures, matches, now):
    """Contexte généré AVANT la sélection et stocké dans le ticket lui-même."""
    news = read(root/'data/news-checks.json', {'days':{}}); out = {}
    for m in fixtures:
        m = dict(m, matchId=m.get('matchId',m.get('id')), matchIds=[m.get('matchId',m.get('id'))],refs=[])
        c = context.build(m,matches,news,now);c['markets'] = context.markets_for(root,m,now)
        c['selectionUse']='Contexte utilisé comme filtre avant les nouveaux tickets ; les coefficients sportifs sont appris séparément, sans ajustement arbitraire pour les absences.'
        out[context.key(m)] = c
    return out


def context_gate(c, now, pick=None):
    reasons = []
    if not c or not c.get('prospective') or not fresh(c.get('generatedAt'),now,RULES['contextMaxMinutes']):
        return ['Contexte absent, après coup ou vieux de plus d’une heure']
    if stamp(c.get('kickoff')) is None or stamp(c['kickoff']) <= now: return ['Rencontre commencée']
    for side in ['homeAnalysis','awayAnalysis']:
        t = c[side]
        if t['form']['matches'] < RULES['minimumRecentMatches']: reasons.append(t['name']+' : moins de cinq résultats retrouvés')
        if t['venueForm']['matches'] < RULES['minimumVenueMatches']: reasons.append(t['name']+' : historique domicile/extérieur insuffisant')
        if t['conflictingMatches']: reasons.append(t['name']+' : historique contradictoire ou ambigu')
        if t['restHours'] is None or t['restHours'] < RULES['minimumRestHours']: reasons.append(t['name']+' : récupération inconnue ou inférieure à 72 heures')
        if t['lastFive'] and (now-stamp(t['lastFive'][0]['kickoff'])).total_seconds()>60*86400: reasons.append(t['name']+' : historique trop ancien')
    n = c['news']; at = stamp(n.get('checkedAt'))
    if not n.get('usable') or n.get('verdict') != 'ok' or not at or not 0 <= (now-at).total_seconds() <= RULES['newsMaxHours']*3600:
        reasons.append('Actualité non vérifiée depuis moins de 24 h ou alerte sur les absences/rotations')
    # Les anciennes recherches sont propres à un pari : un ok Milan ne valide pas son adversaire.
    if pick and context.core(n.get('pick','')) != context.core(pick): reasons.append('Actualité non vérifiée pour cette sélection précise')
    return reasons


def observe(docs,state,report,contexts,resolve,now):
    by = {}; day = now.astimezone(PARIS).date()
    for doc in docs:
        if not doc or doc.get('status')!='ok' or doc.get('bookKey')!='winamax_fr' or doc.get('est') or doc.get('quoteSource') not in API_SOURCES: continue
        for m in doc.get('matches',[]):
            t = stamp(m.get('kickoff')); league = m.get('league')
            if not t or t <= now or t.astimezone(PARIS).date()!=day or m.get('sport')!='football' or m.get('bookKey')!='winamax_fr' or m.get('est') or m.get('quoteSource') not in API_SOURCES or m.get('score') or not fresh(m.get('asOf'),now): continue
            for g in m.get('markets',[]):
                if g.get('family')!='h2h' or g.get('bookKey')!='winamax_fr' or g.get('est') or g.get('quoteSource') not in API_SOURCES or not fresh(g.get('asOf'),now): continue
                os = g.get('outcomes',[])
                if len(os)!=3 or {o.get('code') for o in os}!={'1','X','2'}: continue
                prices=[next(o.get('odds') for o in os if o.get('code')==c) for c in ['1','X','2']]
                if any(type(o) not in (int,float) or not math.isfinite(o) or not 1<o<1000 for o in prices): continue
                h,a=resolve(league,m['home']),resolve(league,m['away']); model_reasons=[]
                if not h or not a or h==a: model_reasons.append('Identité d’équipe ambiguë')
                else: model_reasons=state.coverage(league,h,a,day.toordinal())['reasons']
                p,x=(None,None) if model_reasons else predict(state,league,h,a,day.toordinal(),report)
                c=contexts.get(context.key(m)); gates={}
                for side in [0,2]:
                    pick='Victoire '+m['home' if side==0 else 'away']
                    gates[str(side)]=model_reasons+context_gate(c,now,pick)
                    if not model_reasons: gates[str(side)]+=state.sporting_gate(league,h,a,day.toordinal(),side)
                    if c:
                        selected=c['homeAnalysis' if side==0 else 'awayAnalysis']
                        if selected['form']['losses']>=3: gates[str(side)].append('Équipe soutenue : au moins trois défaites dans les cinq dernières rencontres connues')
                row=dict(matchId=m['id'],sport='football',league=league,home=m['home'],away=m['away'],kickoff=m['kickoff'],date=str(day),asOf=g['asOf'],prices=prices,
                    probabilities=p,marketProbabilities=market_probs(prices),features=x,modelId=VERSION,gates=gates,context=c)
                k=context.key(m)
                if k not in by or stamp(row['asOf'])>stamp(by[k]['asOf']):by[k]=row
    return list(by.values())


def choose(observations, method, ignore_news=False):
    r=RULES[method]; pool=[]
    for m in observations:
        if m['probabilities'] is None: continue
        for i in [0,2]:
            reasons=m['gates'][str(i)]
            if ignore_news: reasons=[s for s in reasons if not s.startswith(('Actualité non vérifiée','Actualité non vérifiée pour'))]
            if reasons: continue
            p=m['probabilities'][i];o=m['prices'][i];guarded=max(0,p-RULES['haircut'])
            if p<r['minLegProbability'] or not 1.1<=o<=3 or guarded*o-1<RULES['minimumEdge']: continue
            pool.append(dict(matchId=m['matchId'],sport='football',league=m['league'],home=m['home'],away=m['away'],kickoff=m['kickoff'],date=m['date'],asOf=m['asOf'],bookKey='winamax_fr',est=False,quoteSource='api',
                code='1' if i==0 else '2',label='Victoire '+m['home' if i==0 else 'away'],o=o,p=p,guardedProbability=guarded,edge=guarded*o-1,marketProbability=m['marketProbabilities'][i],probabilityMethod=VERSION,
                contextId=m['context']['id'],contextGeneratedAt=m['context']['generatedAt'],contextHash=digest(m['context']),contextSnapshot=m['context'],features=m['features']))
    best=None
    for legs in itertools.combinations(pool,r['legs']):
        teams=[context.core(t) for l in legs for t in [l['home'],l['away']]]
        if len(set(teams))!=len(teams):continue
        odds=math.prod(l['o'] for l in legs);p=math.prod(l['p'] for l in legs);guarded=math.prod(l['guardedProbability'] for l in legs)
        if not r['minOdds']<=odds<=r['maxOdds'] or p<r['minProbability'] or guarded*odds-1<RULES['minimumEdge']:continue
        rank=(guarded*odds-1,p)
        if best is None or rank>best[0]:best=(rank,dict(legs=list(legs),odds=odds,probability=p,guardedProbability=guarded,edge=guarded*odds-1))
    return best[1] if best else None


def manifest(root, report):
    files=['contextual_paper.py','contextual_probability.py','match_context.py','sports_probability.py','sports_paper.py','update_scores.py']
    return dict(rules=RULES,reportHash=digest(report),codeHashes={f:hashlib.sha256((root/'scripts'/f).read_bytes()).hexdigest() for f in files})


def settle(records, matches, now):
    for r in records:
        if r['status']!='pending':continue
        outcomes=[]
        for l in r['legs']:
            found=[]
            for m in matches:
                t=stamp(m.get('kickoff'));at=stamp(m.get('scoreUpdatedAt'))
                if not t or t>=now or abs((t-stamp(l['kickoff'])).total_seconds())>900 or not final(m):continue
                if m.get('scoreUpdatedAt') and (at is None or at>now):continue
                same_id=m.get('id')==l['matchId']
                same_names=all(context.core(m.get(k,''))==context.core(l[k]) for k in ['home','away'])
                if not same_id and not same_names:continue
                if t.astimezone(PARIS).date()==now.astimezone(PARIS).date() and m.get('completed') is not True and m.get('scoreStatus')!='final':continue
                found.append(m['score'].replace(' ',''))
            if len(set(found))!=1:outcomes.append(None);continue
            h,a=map(int,found[0].split('-'));won=h>a if l['code']=='1' else a>h
            outcomes.append(won);l['result']='won' if won else 'lost'
        if False in outcomes or outcomes and all(v is True for v in outcomes):
            r['status']='lost' if False in outcomes else 'won';r['settledAt']=now.isoformat();r['resultSource']='application-football-score'
    return records


def main(root,now,preview=False):
    report=read(root/'data/contextual-model-report.json')
    if not report or report.get('modelId')!=VERSION or report.get('oddsAreModelInputs') is not False:raise ValueError('Rapport contextuel absent ou incompatible')
    raw,cache=known_history(root,now);resolve=identities(cache);hs,conflicts=sporting_history(raw,resolve,now);state=make_state(hs)
    docs=[read(root/'data/sports'/f) for f in ['football.json','football-goals.json']]
    fixtures={context.key(m):m for d in docs if d for m in d.get('matches',[])
        if stamp(m.get('kickoff')) and stamp(m['kickoff'])>now and stamp(m['kickoff']).astimezone(PARIS).date()==now.astimezone(PARIS).date()
        and m.get('league') in LEAGUES and fresh(m.get('asOf'),now)
        and any(g.get('family')=='h2h' and fresh(g.get('asOf'),now) for g in m.get('markets',[]))}
    contexts=contexts_for(root,fixtures.values(),raw,now);observations=observe(docs,state,report,contexts,resolve,now)
    # Les candidats de recherche passent au filtre existant, dans son budget habituel. Aucun appel réseau ici.
    proposals=[]
    for method in METHODS:
        t=choose(observations,method,ignore_news=True)
        if t:
            for l in t['legs']:
                if not any(x['matchId']==l['matchId'] and x['code']==l['code'] for x in proposals):proposals.append({k:v for k,v in l.items() if k!='contextSnapshot'})
    if preview:
        write(root/'data/contextual-candidates.json',dict(asOf=now.isoformat(),mode='paper',realMoneyEnabled=False,legs=proposals));return
    path=root/'data/contextual-paper-v2.json';frozen=manifest(root,report)
    j=read(path,dict(schemaVersion=1,manifest=dict(frozen,startedAt=now.isoformat()),records=[]))
    suspended=any(j['manifest'].get(k)!=v for k,v in frozen.items())
    current=dict(schemaVersion=1,modelId=VERSION,mode='paper',realMoneyEnabled=False,asOf=now.isoformat(),historyMatches=len(hs),conflictingMatches=conflicts,reportHash=digest(report),status='suspended' if suspended else 'running',observations=observations,
        reason='Modèle ou règles modifiés : nouvelles propositions suspendues, historique conservé.' if suspended else None)
    day=str(now.astimezone(PARIS).date())
    if not suspended:
        for method in METHODS:
            id=RULES['version']+'|'+day+'|'+method
            if any(r['id']==id and r['status']!='no_pick' for r in j['records']):continue
            t=choose(observations,method)
            if not observations:continue
            previous=[r for r in j['records'] if r['id']==id]
            # La première décision du jour est figée, y compris une abstention.
            if previous:continue
            j['records'].append(dict(id=id,day=day,method=method+'_context',sport='football',version=RULES['version'],modelId=VERSION,createdAt=now.isoformat(),mode='paper',realMoneyEnabled=False,executionVerified=False,
                unitStake=1 if t else 0,simulatedStake=RULES[method]['stake'] if t else 0,currency='EUR',status='pending' if t else 'no_pick',odds=t['odds'] if t else None,probability=t['probability'] if t else None,legs=t['legs'] if t else [],
                guardedProbability=t['guardedProbability'] if t else None,edge=t['edge'] if t else None,reportHash=digest(report),historyHash=digest(hs),
                reason=None if t else 'Aucun match ne satisfait simultanément données sportives, contexte vérifié et avantage prudent face à Winamax.'))
    scores=[m for p in (root/'data/days').glob('*.json') for m in read(p,{}).get('matches',[])]
    settle(j['records'],scores,now);write(path,j);write(root/'data/contextual-model-current.json',current)
    # Les fiches qui ont effectivement guidé la sélection sont consultables, y compris les refus.
    out=read(root/'data/match-analyses.json',dict(schemaVersion=1,entries={}))
    for k,c in contexts.items():
        previous=out['entries'].get(k)
        if previous and previous.get('prospective') and now>=stamp(previous['kickoff']):continue
        if previous:
            old={k:v for k,v in previous.items() if k not in ('generatedAt','revisions')}
            new={k:v for k,v in c.items() if k!='generatedAt'}
            if old==new:continue
            c['revisions']=previous.get('revisions',[])+[{k:v for k,v in previous.items() if k!='revisions'}]
        out['entries'][k]=c
    out['updatedAt']=now.isoformat();write(root/'data/match-analyses.json',out)
    print(f'Tickets contextuels fictifs : {len(hs)} résultats, {len(observations)} matchs cotés ; aucun ordre réel.')


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);a.add_argument('--now');a.add_argument('--preview',action='store_true');args=a.parse_args()
    now=stamp(args.now) if args.now else datetime.now(timezone.utc)
    if now is None:raise ValueError('Heure invalide')
    main(args.root,now,args.preview)
