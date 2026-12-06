import copy
import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import contextual_paper as P
import contextual_probability as M
import match_context as C

ROOT=Path(__file__).resolve().parents[1]
NOW=datetime(2026,12,6,8,tzinfo=timezone.utc)
REPORT=json.loads((ROOT/'data/contextual-model-report.json').read_text())


def rows():
    out=[]
    for team in ['Alpha','Bravo']:
        for i,day in enumerate(['2026-11-01','2026-11-08','2026-11-15','2026-11-22','2026-11-29','2026-12-02']):
            h,a=(team,'Other'+str(i)) if i%2==0 else ('Other'+str(i),team)
            out.append(dict(id=team+str(i),home=h,away=a,league='PL',kickoff=day+'T15:00Z',score='2-0' if i%2==0 else '0-2',source='ESPN',sourceUrl='https://www.espn.com/a',observedAt='2026-12-05T07:00Z',aliases={'home':[h],'away':[a]}))
    for i in range(25):
        out.append(dict(out[0],id='filler'+str(i),home='Fill'+str(i),away='Else'+str(i)))
    return out


def fixture():
    return dict(id='next',matchId='next',matchIds=['next'],home='Alpha',away='Bravo',league='PL',sport='football',kickoff='2026-12-06T20:00Z',refs=[])


def news():
    return {'days':{'2026-12-06':{'checks':{'next':dict(home='Alpha',away='Bravo',kickoff='2026-12-06T20:00Z',pick='Victoire Alpha',checkedAt='2026-12-06T07:45Z',verdict='ok',reason='Effectif vérifié',absents=[],sources=['https://club.example/news'])}}}}


def doc(price=1.6):
    m=dict(fixture(),bookKey='winamax_fr',est=False,quoteSource='api',asOf='2026-12-06T07:45Z',markets=[dict(family='h2h',bookKey='winamax_fr',quoteSource='api',asOf='2026-12-06T07:45Z',outcomes=[dict(code=k,odds=v) for k,v in zip(['1','X','2'],[price,4.,6.])])])
    return dict(status='ok',bookKey='winamax_fr',matches=[m])


def setup():
    rs=rows();resolve=P.identities({});hs,_=P.sporting_history(rs,resolve,NOW);state=P.make_state(hs)
    c=C.build(fixture(),rs,news(),NOW);c['markets']=[]
    return state,{C.key(fixture()):c},resolve


class ContextualTests(unittest.TestCase):
    def test_probability_uses_sporting_inputs_not_odds(self):
        state,c,resolve=setup()
        a=P.observe([doc(1.6)],state,REPORT,c,resolve,NOW)[0]
        b=P.observe([doc(2.)],state,REPORT,c,resolve,NOW)[0]
        self.assertEqual(a['probabilities'],b['probabilities']);self.assertNotEqual(a['marketProbabilities'],b['marketProbabilities'])
        changed=M.ContextState()
        for i in range(20):changed.update('PL','alpha','bravo',NOW.date().toordinal()-30+i,4,0)
        self.assertNotEqual(M.predict(state,'PL','alpha','bravo',NOW.date().toordinal(),REPORT)[0],M.predict(changed,'PL','alpha','bravo',NOW.date().toordinal(),REPORT)[0])

    def test_future_and_same_day_scores_never_change_model(self):
        rs=rows();resolve=P.identities({});a,_=P.sporting_history(rs,resolve,NOW)
        extra=dict(rs[0],kickoff='2026-12-06T06:00Z',score='20-0')
        future=dict(rs[0],kickoff='2026-12-07T06:00Z',score='0-20')
        acquired_later=dict(rs[0],home='Future',observedAt='2026-12-07T06:00Z')
        b,_=P.sporting_history(rs+[extra,future,acquired_later],resolve,NOW)
        self.assertEqual(a,b)

    def test_alias_dedup_and_conflicting_scores(self):
        cache={'catalogs':{'PL':{'teams':[dict(id='1',names=['Alpha FC','Alpha'])]}}}
        resolve=P.identities(cache);r=rows()[0];hs,n=P.sporting_history([r,dict(r,home='Alpha FC')],resolve,NOW)
        self.assertEqual(len(hs),1);self.assertEqual(n,0)
        hs,n=P.sporting_history([r,dict(r,score='0-2')],resolve,NOW);self.assertEqual(hs,[]);self.assertEqual(n,1)
        cache['catalogs']['PL']['teams'].append(dict(id='2',names=['Alpha']))
        self.assertIsNone(P.identities(cache)('PL','Alpha'))

    def test_context_blocks_missing_news_wrong_pick_old_news_and_alert(self):
        _,cs,_=setup();c=next(iter(cs.values()))
        self.assertEqual(P.context_gate(c,NOW,'Victoire Alpha'),[])
        self.assertTrue(P.context_gate(c,NOW,'Victoire Bravo'))
        for patcher in [lambda c:c['news'].update(usable=False),lambda c:c['news'].update(verdict='douteux'),lambda c:c['news'].update(checkedAt='2026-12-04T07:00Z'),lambda c:c.update(prospective=False),lambda c:c.update(generatedAt='2026-12-06T09:00Z')]:
            x=copy.deepcopy(c);patcher(x);self.assertTrue(P.context_gate(x,NOW,'Victoire Alpha'))

    def test_short_rest_sparse_venue_and_conflict_block(self):
        _,cs,_=setup();c=next(iter(cs.values()))
        for field,value in [('restHours',60),('restHours',None),('conflictingMatches',1),('venueForm',dict(matches=2)),('form',dict(matches=4))]:
            x=copy.deepcopy(c);x['homeAnalysis'][field]=value;self.assertTrue(P.context_gate(x,NOW,'Victoire Alpha'))

    def test_estimated_future_stale_and_wrong_book_quotes_are_rejected(self):
        state,c,resolve=setup()
        for change in [lambda d:d.update(bookKey='other'),lambda d:d['matches'][0].update(quoteSource='user'),lambda d:d['matches'][0].update(est=True),lambda d:d['matches'][0].update(kickoff='2026-12-06T06:00Z'),lambda d:d['matches'][0]['markets'][0].update(asOf='2026-12-06T09:00Z'),lambda d:d['matches'][0]['markets'][0].update(asOf='2026-12-06T06:00Z'),lambda d:d['matches'][0]['markets'][0].update(outcomes=[])]:
            d=doc();change(d);self.assertEqual(P.observe([d],state,REPORT,c,resolve,NOW),[])

    def test_native_normalized_api_feed_and_archive_keep_original_timestamp(self):
        state,c,resolve=setup();d=doc();d['matches'][0].pop('quoteSource');d['matches'][0]['markets'][0].pop('quoteSource')
        self.assertEqual(len(P.observe([d],state,REPORT,c,resolve,NOW)),1)
        d['matches'][0]['markets'][0]['quoteSource']='api-archive';self.assertEqual(len(P.observe([d],state,REPORT,c,resolve,NOW)),1)
        d['matches'][0]['markets'][0]['asOf']='2026-12-05T07:45Z';self.assertEqual(P.observe([d],state,REPORT,c,resolve,NOW),[])

    def test_context_is_required_and_frozen_inside_selected_ticket(self):
        state,c,resolve=setup();o=P.observe([doc()],state,REPORT,c,resolve,NOW)[0];o['probabilities']=[.8,.1,.1]
        t=P.choose([o],'safe');self.assertIsNotNone(t);leg=t['legs'][0]
        self.assertEqual(leg['contextHash'],P.digest(leg['contextSnapshot']));self.assertEqual(leg['contextGeneratedAt'],NOW.isoformat())
        o['gates']['0']=['Actu manquante'];self.assertIsNone(P.choose([o],'safe'))
        o['gates']['0']=[];o['probabilities']=[.5,.3,.2];self.assertIsNone(P.choose([o],'safe'))

    def test_very_safe_requires_ninety_percent_and_algo_distinct_games(self):
        state,c,resolve=setup();a=P.observe([doc(1.25)],state,REPORT,c,resolve,NOW)[0];a['probabilities']=[.89,.06,.05]
        self.assertIsNone(P.choose([a],'tres_sur'));a['probabilities']=[.92,.04,.04];self.assertIsNotNone(P.choose([a],'tres_sur'))
        a['prices'][0]=1.5;a['probabilities']=[.8,.1,.1];b=copy.deepcopy(a);b.update(matchId='b',home='Charlie',away='Delta')
        self.assertEqual(len(P.choose([a,b],'algo')['legs']),2);b['home']='Alpha';self.assertIsNone(P.choose([a,b],'algo'))

    def test_predictions_freeze_old_histories_untouched_and_code_change_suspends(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'data/days').mkdir(parents=True);(root/'data/sports').mkdir();(root/'scripts').mkdir()
            for f in ['contextual_paper.py','contextual_probability.py','match_context.py','sports_probability.py','sports_paper.py','update_scores.py']:shutil.copy(ROOT/'scripts'/f,root/'scripts'/f)
            P.write(root/'data/contextual-model-report.json',REPORT);P.write(root/'data/news-checks.json',news());P.write(root/'data/days/2026-12-05.json',dict(matches=rows()));P.write(root/'data/sports/football.json',doc())
            old=root/'data/tres-sur-tests.json';old.write_text('{"records": [{"id": "old", "probability": 0.6}]}');before=old.read_bytes()
            with patch.object(P,'predict',return_value=([.92,.04,.04],[0]*6)):P.main(root,NOW)
            first=P.read(root/'data/contextual-paper-v2.json');self.assertTrue(any(r['status']=='pending' for r in first['records']))
            P.write(root/'data/sports/football.json',doc(2.));P.main(root,NOW+timedelta(minutes=1))
            self.assertEqual(P.read(root/'data/contextual-paper-v2.json')['records'],first['records']);self.assertEqual(old.read_bytes(),before)
            for r in first['records']:self.assertEqual(r['mode'],'paper');self.assertFalse(r['realMoneyEnabled'])
            (root/'scripts/contextual_probability.py').write_text('# changed')
            P.main(root,NOW+timedelta(days=1));self.assertEqual(P.read(root/'data/contextual-model-current.json')['status'],'suspended')
            self.assertEqual(P.read(root/'data/contextual-paper-v2.json')['records'],first['records'])

    def test_report_never_claims_full_context_or_profit_validation(self):
        self.assertFalse(REPORT['fullContextBacktested']);self.assertFalse(REPORT['productionEnabled']);self.assertFalse(REPORT['confirmatory']);self.assertFalse(REPORT['oddsAreModelInputs'])
        self.assertLess(REPORT['rules']['algo']['netUnits'],0)

    def test_settlement_uses_final_scores_only_and_handles_source_ids(self):
        state,c,resolve=setup();o=P.observe([doc()],state,REPORT,c,resolve,NOW)[0];o['probabilities']=[.8,.1,.1];t=P.choose([o],'safe')
        r=dict(status='pending',probability=t['probability'],legs=t['legs']);before=copy.deepcopy(r)
        score=dict(fixture(),id='another-source',score='2-0',completed=True)
        later=NOW+timedelta(hours=15)
        for x in [dict(score,scoreStatus='live',completed=False),dict(score,scoreScope='extra_time'),dict(score,scoreUpdatedAt=(later+timedelta(days=1)).isoformat()),dict(score,kickoff='2026-12-07T20:00Z')]:
            self.assertEqual(P.settle([copy.deepcopy(r)],[x],later)[0]['status'],'pending')
        self.assertEqual(P.settle([copy.deepcopy(r)],[score,dict(score,score='0-2')],later)[0]['status'],'pending')
        settled=P.settle([copy.deepcopy(r)],[score],later)[0];self.assertEqual(settled['status'],'won');self.assertEqual(settled['probability'],before['probability']);self.assertEqual(settled['legs'][0]['contextSnapshot'],before['legs'][0]['contextSnapshot'])


if __name__=='__main__':unittest.main()
