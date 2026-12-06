#!/usr/bin/env python3
"""Lecture quotidienne de tous les matchs ; ne sélectionne et ne mise aucun ticket."""
import argparse
import copy
import hashlib
import math
from datetime import datetime, timezone
from pathlib import Path
import contextual_paper as P
import match_context as C
from contextual_probability import VERSION, predict
from sports_paper import stamp, read, write, digest, market_probs, PARIS

VERSION_TRENDS='daily-trends-v1'


def prices(values):
    return len(values)==3 and all(type(v) in (float,int) and math.isfinite(v) and 1<v<1000 for v in values)


def fixtures(root,now):
    day=str(now.astimezone(PARIS).date());out={}
    documents=[read(root/'data/days'/f'{day}.json',{}),read(root/'data/sports/football.json',{}),read(root/'data/sports/football-goals.json',{})]
    for doc in documents:
        for m in doc.get('matches',[]):
            t=stamp(m.get('kickoff'))
            if not t or str(t.astimezone(PARIS).date())!=day or not m.get('home') or not m.get('away') or m.get('sport','football')!='football':continue
            k=C.key(m)
            if k not in out:out[k]=copy.deepcopy(m)
    return sorted(out.values(),key=lambda m:m['kickoff'])


def quote_for(root,m,docs,now):
    options=[]
    for doc in docs:
        if not doc or doc.get('bookKey')!='winamax_fr' or doc.get('est') or doc.get('quoteSource') not in P.API_SOURCES:continue
        for x in doc.get('matches',[]):
            if not stamp(x.get('kickoff')) or C.key(x)!=C.key(m) or x.get('bookKey')!='winamax_fr' or x.get('est') or x.get('quoteSource') not in P.API_SOURCES:continue
            for g in x.get('markets',[]):
                if g.get('family')!='h2h' or g.get('unit','match')!='match' or g.get('bookKey')!='winamax_fr' or g.get('est') or g.get('quoteSource') not in P.API_SOURCES:continue
                os=g.get('outcomes',[]);at=stamp(g.get('asOf'))
                if len(os)!=3 or {o.get('code') for o in os}!={'1','X','2'} or not at or at>now or at>=stamp(m['kickoff']):continue
                values=[next(o.get('odds') for o in os if o.get('code')==c) for c in ['1','X','2']]
                if prices(values):options.append(dict(prices=values,asOf=g['asOf'],source='winamax_api',label='Winamax',fresh=P.fresh(g['asOf'],now)))
    own=m.get('mine') or {};at=stamp(own.get('asOf'));values=[own.get(k) for k in ['o1','oX','o2']]
    if own.get('bookKey')=='winamax_fr' and own.get('quoteSource') in ('api','oddspapi') and not own.get('est') and at and at<=now and at<stamp(m['kickoff']) and prices(values):
        options.append(dict(prices=values,asOf=own['asOf'],source='winamax_api',label='Winamax',fresh=P.fresh(own['asOf'],now)))
    if options:return max(options,key=lambda q:stamp(q['asOf']))
    # Ces nombres existent dans le calendrier, mais ne deviennent jamais des prix Winamax vérifiés.
    values=[m.get(k) for k in ['o1','oX','o2']]
    if prices(values):return dict(prices=values,asOf=None,source='calendar_unverified',label='Cotes du calendrier · bookmaker et heure non vérifiés',fresh=False)
    return None


def form_for(name,side,league,matches,now,kickoff,cache):
    k=C.core(name)
    if k not in cache:cache[k]=C.history_for(name,matches,now)
    rows,conflicts=cache[k];recent=rows[:5];venue=[r for r in rows if r['venue']==side][:5]
    return dict(name=name,form=C.summary(recent),sequence=[r['result'] for r in reversed(recent)],venueForm=C.summary(venue),
        competitionForm=C.summary([r for r in rows if r['league']==league]),
        restHours=(kickoff-stamp(rows[0]['kickoff'])).total_seconds()/3600 if rows else None,
        lastMatchAt=rows[0]['kickoff'] if rows else None,conflictingMatches=conflicts,
        sources=list(dict.fromkeys(r['sourceUrl'] for r in recent if C.url(r.get('sourceUrl')))))


def ticket_info(m,journal,current,now):
    selected=[]
    for r in journal.get('records',[]):
        if r.get('status')=='no_pick' or not stamp(r.get('createdAt')) or stamp(r['createdAt'])>now:continue
        if any(stamp(l.get('kickoff')) and C.key(l)==C.key(m) for l in r.get('legs',[])):
            selected.append(dict(id=r['id'],method=r['method'],createdAt=r['createdAt']))
    reasons=[];asof=stamp(current.get('asOf'))
    if asof and asof<=now:
        for o in current.get('observations',[]):
            if stamp(o.get('kickoff')) and C.key(o)==C.key(m):
                reasons=list(dict.fromkeys(o.get('gates',{}).get('0',[])+o.get('gates',{}).get('2',[])));break
    return dict(retained=bool(selected),records=selected,reasons=reasons)


def generate(root,now):
    day=str(now.astimezone(PARIS).date());path=root/'data/trends'/f'{day}.json';path.parent.mkdir(parents=True,exist_ok=True)
    out=read(path,dict(schemaVersion=1,version=VERSION_TRENDS,day=day,mode='paper',realMoneyEnabled=False,entries={}))
    raw,cache=P.known_history(root,now);resolve=P.identities(cache);hs,conflicts=P.sporting_history(raw,resolve,now);state=P.make_state(hs)
    report=read(root/'data/contextual-model-report.json',{});journal=read(root/'data/contextual-paper-v2.json',{});current=read(root/'data/contextual-model-current.json',{})
    valid=report.get('modelId')==VERSION and report.get('oddsAreModelInputs') is False
    if valid and journal.get('manifest'):valid=all(journal['manifest'].get(k)==v for k,v in P.manifest(root,report).items())
    docs=[read(root/'data/sports'/f,{}) for f in ['football.json','football-goals.json']];news=read(root/'data/news-checks.json',{});form_cache={}
    code_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    # Un score sans horodatage est acquis maintenant pour les contrôles de chronologie,
    # mais ce remplacement technique ne doit pas créer une révision toutes les 15 minutes.
    history_hash=digest([{k:v for k,v in m.items() if k!='observedAt' or m.get('availabilityKnown',True)} for m in hs])
    for m in fixtures(root,now):
        k=C.key(m);previous=out['entries'].get(k);t=stamp(m['kickoff'])
        if previous and now>=t:continue  # Une tendance enregistrée avant match ne peut pas être réécrite après coup.
        entry=dict(id='trend-'+hashlib.sha256(k.encode()).hexdigest()[:16],matchId=m.get('id',m.get('matchId')),home=m['home'],away=m['away'],league=m.get('league',''),kickoff=m['kickoff'],
            generatedAt=now.isoformat(),prospective=now<t,mode='paper',realMoneyEnabled=False,modelId=VERSION,codeHash=code_hash,reportHash=digest(report),historyHash=history_hash,
            probabilities=None,marketProbabilities=None,source='unavailable',pick=None,relativeFavourite=False,reasons=[],ticket=ticket_info(m,journal,current,now))
        if now>=t or m.get('score'):
            entry['prospective']=False;entry['reasons']=['Avant-match non enregistré : aucune tendance reconstruite après le coup d’envoi.'];out['entries'][k]=entry;continue
        h,a=resolve(m.get('league'),m['home']),resolve(m.get('league'),m['away'])
        reasons=['Modèle sportif absent ou suspendu'] if not valid else ['Identité d’équipe ambiguë'] if not h or not a or h==a else state.coverage(m.get('league'),h,a,now.astimezone(PARIS).date().toordinal())['reasons']
        quote=quote_for(root,m,docs,now);entry['quote']=quote
        if quote:entry['marketProbabilities']=market_probs(quote['prices'])
        if not reasons:
            entry['probabilities'],entry['features']=predict(state,m['league'],h,a,now.astimezone(PARIS).date().toordinal(),report);entry['source']='sporting_model'
        else:
            entry['reasons']=reasons
            if quote:entry['source']='market_only' if quote['source']=='winamax_api' else 'calendar_only'
        q=entry['probabilities'] if entry['probabilities'] is not None else entry['marketProbabilities']
        if q:
            order=sorted(range(3),key=lambda i:q[i],reverse=True)
            if q[order[0]]-q[order[1]]>1e-10:entry['pick']=['1','X','2'][order[0]]
            entry['relativeFavourite']=max(q)<.5
        entry['homeForm']=form_for(m['home'],'home',m.get('league'),raw,now,t,form_cache)
        entry['awayForm']=form_for(m['away'],'away',m.get('league'),raw,now,t,form_cache)
        entry['news']=C.news_for(m,news,now)
        if previous:
            before={k:v for k,v in previous.items() if k not in ('generatedAt','revisions')};after={k:v for k,v in entry.items() if k!='generatedAt'}
            if before==after:continue
            entry['revisions']=previous.get('revisions',[])+[{k:v for k,v in previous.items() if k!='revisions'}]
        out['entries'][k]=entry
    out.update(updatedAt=now.isoformat(),historyMatches=len(hs),conflictingMatches=conflicts)
    write(path,out);print(f'Tendances du {day} : {len(out["entries"])} rencontres décrites ; aucun ticket créé, aucune mise.');return out


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--now');args=p.parse_args();now=stamp(args.now) if args.now else datetime.now(timezone.utc)
    if now is None:raise ValueError('Heure invalide')
    generate(args.root,now)
