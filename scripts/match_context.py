"""Fiches contextuelles sourcées. Aucun score de confiance inventé ni pari placé."""
import copy
import hashlib
import json
from datetime import datetime,timedelta,timezone
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
from update_scores import same_team,team,CLUB_WORDS
from sports_paper import stamp,final
import re,unicodedata
PARIS=ZoneInfo('Europe/Paris')
JOURNALS=['contextual-paper-v2.json','reel-tests.json','tres-sur-tests.json','tres-sur-bas-tests.json','combi-sur-tests.json','paper-tests-v2.json','safe-but-tests.json','simu-tests.json','basket-tennis-tests.json','sports-paper-v1.json']

def read(p,default):
    try:return json.loads(p.read_text())
    except FileNotFoundError:return default

def core(s):
    s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
    value=''.join(t for t in re.findall('[a-z0-9]+',s) if t not in CLUB_WORDS|{'tc'})
    return {'olympiakospiraeus':'olympiacos','intermilan':'internazionale'}.get(value,value)

def key(m):return str(stamp(m['kickoff']).isoformat())+'|'+core(m['home'])+'|'+core(m['away'])

def url(s):
    try:return isinstance(s,str) and urlparse(s).scheme in ('https','http') and bool(urlparse(s).hostname)
    except ValueError:return False

def targets(root,now,limit=16):
    today=now.astimezone(PARIS).date();by={}
    def add(l,ref=None):
        t=stamp(l.get('kickoff'))
        if not t or not today-timedelta(days=1)<=t.astimezone(PARIS).date()<=today or not l.get('home') or not l.get('away') or l.get('sport','football')!='football':return
        k=key(l);x=by.setdefault(k,dict(matchId=l.get('matchId',l.get('id',k)),home=l['home'],away=l['away'],kickoff=l['kickoff'],league=l.get('league',''),refs=[],matchIds=[]))
        id=l.get('matchId',l.get('id'))
        if id and id not in x['matchIds']:x['matchIds'].append(id)
        if ref and ref not in x['refs']:x['refs'].append(ref)
    for p in JOURNALS:
        for r in read(root/'data'/p,{'records':[]})['records']:
            for l in r.get('legs',[]):add(l,dict(id=r['id'],method=r['method'],createdAt=r.get('createdAt'),label=l.get('label',l.get('code'))))
    news=read(root/'data/news-checks.json',{'days':{}})
    for day in [str(today),str(today-timedelta(days=1))]:
        for c in news['days'].get(day,{}).get('checks',{}).values():add(c)
    # Couvrir les rencontres du jour même si aucun ticket n'a encore été figé.
    for m in read(root/'data/days'/f'{today}.json',{'matches':[]})['matches']:add(m)
    for m in read(root/'data/sports/football.json',{'matches':[]})['matches']:add(m)
    return sorted(by.values(),key=lambda m:(stamp(m['kickoff']).astimezone(PARIS).date()!=today,m['league'] not in ('PL','L1','BL','SA','LIGA'),not bool(m['refs']),m['kickoff']))[:limit]

def local_history(root,now):
    out=[]
    for p in sorted((root/'data/days').glob('*.json')):
        for m in read(p,{'matches':[]})['matches']:
            if not stamp(m.get('kickoff')) or not final(m):continue
            known=stamp(m.get('scoreUpdatedAt'))
            if known and known>now:continue
            out.append(dict(id=m.get('id'),home=m['home'],away=m['away'],kickoff=m['kickoff'],league=m.get('league',''),score=m['score'],neutral=False,
                aliases={'home':[m['home']],'away':[m['away']]},source='Historique de l’application',sourceUrl='https://github.com/Miknalson/combi-du-jour/blob/main/data/days/'+p.name,observedAt=m.get('scoreUpdatedAt'),availabilityKnown=bool(m.get('scoreUpdatedAt'))))
    return out

def history_for(name,matches,cutoff,venue=None,league=None):
    grouped={};conflicts=0
    for m in matches:
        t=stamp(m.get('kickoff'))
        if not t or t>=cutoff or not final(m) or (league and m.get('league')!=league):continue
        side=next((s for s in ['home','away'] if same_team(name,m.get('aliases',{}).get(s,[m[s]]),m.get('league',''))),None)
        if not side or venue and (m.get('neutral') or side!=venue):continue
        other='away' if side=='home' else 'home';hg,ag=map(int,m['score'].split('-'));scored,conceded=(hg,ag) if side=='home' else (ag,hg)
        k=(t.astimezone(PARIS).date().isoformat(),side)
        row=dict(kickoff=m['kickoff'],league=m.get('league',''),opponent=m[other],opponentAliases=m.get('aliases',{}).get(other,[m[other]]),venue='neutral' if m.get('neutral') else side,scored=scored,conceded=conceded,result='V' if scored>conceded else 'N' if scored==conceded else 'D',source=m.get('source'),sourceUrl=m.get('sourceUrl'),observedAt=m.get('observedAt'),availabilityKnown=m.get('availabilityKnown',True))
        grouped.setdefault(k,[]).append(row)
    out=[]
    for rows in grouped.values():
        aliases=[{core(a) for a in r['opponentAliases']+[r['opponent']] if a} for r in rows]
        if not set.intersection(*aliases) or len({(r['scored'],r['conceded']) for r in rows})>1 or (max(stamp(r['kickoff']) for r in rows)-min(stamp(r['kickoff']) for r in rows)).total_seconds()>900:conflicts+=1;continue
        # Même score dans deux sources = une seule rencontre, source ESPN prioritaire.
        rows.sort(key=lambda r:r.get('source')!='ESPN');out.append(rows[0])
    return sorted(out,key=lambda r:r['kickoff'],reverse=True),conflicts

def summary(rows):
    if not rows:return dict(matches=0,wins=0,draws=0,losses=0,goalsFor=0,goalsAgainst=0,ppg=None)
    w=sum(r['result']=='V' for r in rows);d=sum(r['result']=='N' for r in rows)
    return dict(matches=len(rows),wins=w,draws=d,losses=len(rows)-w-d,goalsFor=sum(r['scored'] for r in rows),goalsAgainst=sum(r['conceded'] for r in rows),ppg=(3*w+d)/len(rows))

def team_context(name,matches,cutoff,side,league,kickoff=None):
    rows,conflicts=history_for(name,matches,cutoff);venue,_=history_for(name,matches,cutoff,side);season,_=history_for(name,matches,cutoff,league=league)
    recent=copy.deepcopy(rows[:5])
    for r in recent:
        opponents,_=history_for(r['opponent'],matches,stamp(r['kickoff']),league=r['league']);s=summary(opponents)
        r['opponentBeforeMatch']=s if s['matches']>=5 else None
    rest=((kickoff or cutoff)-stamp(rows[0]['kickoff'])).total_seconds()/3600 if rows else None
    return dict(name=name,lastFive=recent,form=summary(recent),venueForm=summary(venue[:5]),venueMatches=venue[:5],competitionForm=summary(season),restHours=rest,conflictingMatches=conflicts,
        coverage='partiel' if len(rows)<5 else 'au moins cinq rencontres retrouvées',xG=None,xGStatus='Non collectés : aucune statistique inventée')

def news_for(m,store,now):
    day=str(stamp(m['kickoff']).astimezone(PARIS).date())
    for c in store.get('days',{}).get(day,{}).get('checks',{}).values():
        if core(c.get('home',''))==core(m['home']) and core(c.get('away',''))==core(m['away']):
            sources=[s for s in c.get('sources',[]) if url(s)];at=stamp(c.get('checkedAt'))
            usable=bool(at and at<=now and sources and (now-at).total_seconds()<=72*3600)
            return dict(verdict=c.get('verdict','non_verifie') if usable else 'non_verifie',reason=c.get('reason',''),absents=c.get('absents',[]),sources=sources,checkedAt=c.get('checkedAt'),usable=usable,officialLineup=False,pick=c.get('pick','Sélection non précisée'))
    return dict(verdict='non_verifie',reason='Absences et composition non vérifiées dans les données disponibles.',absents=[],sources=[],checkedAt=None,usable=False,officialLineup=False)

def build(m,matches,news,now):
    kickoff=stamp(m['kickoff']);cutoff=min(now,kickoff);a=team_context(m['home'],matches,cutoff,'home',m['league'],kickoff);b=team_context(m['away'],matches,cutoff,'away',m['league'],kickoff);n=news_for(m,news,now)
    warnings=[]
    for x in [a,b]:
        if x['form']['matches']<5:warnings.append(x['name']+' : moins de cinq résultats retrouvés.')
        if x['form']['losses']>=3:warnings.append(x['name']+' : '+str(x['form']['losses'])+' défaites sur les cinq dernières rencontres connues.')
        if sum(r['conceded']>0 for r in x['lastFive'])>=4:warnings.append(x['name']+' : a encaissé dans au moins quatre des cinq dernières rencontres connues.')
        if x['restHours'] is not None and x['restHours']<72:warnings.append(x['name']+' : moins de 72 h entre les coups d’envoi.')
        if x['conflictingMatches']:warnings.append(x['name']+' : résultats contradictoires ou identités ambiguës exclus.')
    if n['verdict']=='douteux':warnings.append('Alerte d’actualité : '+n['reason'])
    if not n['usable']:warnings.append('Actu non vérifiée : ne pas confondre absence d’information et absence de blessés.')
    status='réserves' if n['verdict']=='douteux' else 'incomplète' if min(a['form']['matches'],b['form']['matches'])<5 or not n['usable'] else 'documentée'
    return dict(schemaVersion=1,id='context-'+hashlib.sha256(key(m).encode()).hexdigest()[:16],matchId=m['matchId'],matchIds=m['matchIds'],home=m['home'],away=m['away'],kickoff=m['kickoff'],league=m['league'],generatedAt=now.isoformat(),prospective=now<kickoff,mode='paper',realMoneyEnabled=False,status=status,
        refs=m['refs'],homeAnalysis=a,awayAnalysis=b,news=n,warnings=warnings,
        conclusion='Réserves identifiées : examiner les faits ci-dessous avant de retenir cette sélection.' if status=='réserves' else 'Analyse encore incomplète ; aucune confiance élevée justifiée.' if status=='incomplète' else 'Contexte documenté, sans garantie ni validation de rentabilité.',
        probabilityAdjustment=None,probabilityNote='Cette fiche ne modifie pas les probabilités ni les sélections déjà figées. Les effets des absences ne sont pas chiffrés sans modèle validé.')

def markets_for(root,m,now):
    out={}
    for file in ['football.json','football-goals.json']:
        d=read(root/'data/sports'/file,{})
        if d.get('bookKey')!='winamax_fr':continue
        for x in d.get('matches',[]):
            if not stamp(x.get('kickoff')) or key(x)!=key(m) or x.get('bookKey')!='winamax_fr':continue
            for g in x.get('markets',[]):
                at=stamp(g.get('asOf'))
                if g.get('bookKey')!='winamax_fr' or g.get('family') not in ['h2h','btts','totals'] or not at or at>now or at>=stamp(m['kickoff']) or g.get('est') or g.get('quoteSource') in ['user','estimate']:continue
                for o in g.get('outcomes',[]):
                    price=o.get('odds')
                    if type(price) not in [int,float] or not 1<price<1000:continue
                    k=(g.get('id'),o.get('code'))
                    r=dict(code=o.get('code'),label=o.get('label',o.get('code')),odds=price,asOf=g['asOf'],fresh=0<=(now-at).total_seconds()<=3600 and now<stamp(m['kickoff']),book='Winamax France')
                    if k not in out or stamp(r['asOf'])>stamp(out[k]['asOf']):out[k]=r
    # Match retiré du flux par le filtre : les relevés API Winamax du jour restent consultables.
    day=str(stamp(m['kickoff']).astimezone(PARIS).date())
    for x in read(root/'data/days'/f'{day}.json',{'matches':[]})['matches']:
        if not stamp(x.get('kickoff')) or key(x)!=key(m):continue
        own=x.get('mine') or {}
        if own.get('bookKey')!='winamax_fr':continue
        def add(code,label,price,at,source):
            atime=stamp(at)
            if source not in ['api','oddspapi'] or not atime or atime>now or atime>=stamp(m['kickoff']) or type(price) not in [int,float] or not 1<price<1000:return
            if any(r['code']==code for r in out.values()):return
            out[('archive',code)]=dict(code=code,label=label,odds=price,asOf=at,fresh=0<=(now-atime).total_seconds()<=3600 and now<stamp(m['kickoff']),book='Winamax France')
        if all(type(own.get(k)) in [int,float] and own[k]>1 for k in ['o1','oX','o2']):
            for code,k,label in [('1','o1','Victoire '+m['home']),('X','oX','Match nul'),('2','o2','Victoire '+m['away'])]:add(code,label,own[k],own.get('asOf'),own.get('quoteSource'))
        for line,q in own.get('ou',{}).items():
            if not isinstance(q,dict) or not re.fullmatch(r'\d+(?:\.\d+)?',line):continue
            if all(type(q.get(k)) in [int,float] and q[k]>1 for k in ['o','u']):
                add('O'+line,'Plus de '+line+' buts',q['o'],q.get('asOf',own.get('asOf')),q.get('quoteSource',own.get('quoteSource')))
                add('U'+line,'Moins de '+line+' buts',q['u'],q.get('asOf',own.get('asOf')),q.get('quoteSource',own.get('quoteSource')))
    return list(out.values())


def save_contexts(root,matches,now):
    path=root/'data/match-analyses.json';out=read(path,dict(schemaVersion=1,entries={}))
    news=read(root/'data/news-checks.json',{'days':{}})
    for m in targets(root,now):
        k=key(m);prev=out['entries'].get(k)
        if prev and prev['prospective'] and now>=stamp(m['kickoff']):continue
        c=build(m,matches,news,now);c['markets']=markets_for(root,m,now)
        if prev:
            a={k:v for k,v in c.items() if k!='generatedAt'};b={k:v for k,v in prev.items() if k not in ('generatedAt','revisions')}
            if a==b:continue
            c['revisions']=prev.get('revisions',[])+[{k:v for k,v in prev.items() if k!='revisions'}]
        out['entries'][k]=c
    out['updatedAt']=now.isoformat();path.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');return out
