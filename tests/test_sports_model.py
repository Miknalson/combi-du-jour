import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from sports_probability import SportsState, probabilities, VERSION
import sports_paper as paper

NOW=datetime(2026,11,30,8,tzinfo=timezone.utc)

def doc(price=1.8):
    return dict(status='ok',bookKey='winamax_fr',matches=[dict(id='a',sport='football',league='PL',home='A',away='B',kickoff='2026-11-30T18:00Z',asOf='2026-11-30T07:50Z',bookKey='winamax_fr',markets=[dict(family='h2h',bookKey='winamax_fr',asOf='2026-11-30T07:50Z',outcomes=[dict(code=c,odds=o) for c,o in zip(['1','X','2'],[price,4.,5.])])])])

def state():
    s=SportsState();day=NOW.date().toordinal()
    for i in range(30):s.update('PL','A','B',day-40+i,2,1)
    return s

REPORT=dict(parameters=dict(rho=-.04,theta=[1.,0.,0.]))

class SportingTests(unittest.TestCase):
    def test_distribution(self):
        for rates in [[.2,.2],[4.5,.2],[.2,4.5],[1.5,1.2]]:
            p=probabilities(rates,-.04,[.71,-.16,.06]);self.assertAlmostEqual(sum(p),1);self.assertTrue(all(0<x<1 for x in p))

    def test_independent_of_bookmaker_prices(self):
        a=paper.observe([doc(1.6)],state(),REPORT,NOW)[0]
        b=paper.observe([doc(2.2)],state(),REPORT,NOW)[0]
        self.assertEqual(a['probabilities'],b['probabilities']);self.assertNotEqual(a['marketProbabilities'],b['marketProbabilities'])

    def test_no_current_day_or_future_score_leakage(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'data/days').mkdir(parents=True)
            m=dict(id='old',league='PL',home='A',away='B',kickoff='2026-11-29T18:00Z',score='2-1')
            current=dict(m,id='today',kickoff='2026-11-30T06:00Z',score='9-0',completed=True)
            future=dict(m,id='future',kickoff='2026-12-01T06:00Z',score='12-0')
            path=root/'data/days/2026-11-30.json';path.write_text(json.dumps(dict(matches=[m,current,future])))
            hs,_=paper.history(root,NOW);self.assertEqual([m['id'] for m in hs],['old'])
            initial=paper.state_from(hs).lambdas('PL','A','B',NOW.date().toordinal())
            current['score']='0-20';future['score']='20-0';path.write_text(json.dumps(dict(matches=[m,current,future])))
            self.assertEqual(initial,paper.state_from(paper.history(root,NOW)[0]).lambdas('PL','A','B',NOW.date().toordinal()))
            m['scoreUpdatedAt']='2026-12-02T08:00Z';path.write_text(json.dumps(dict(matches=[m])));self.assertEqual(paper.history(root,NOW)[0],[])

    def test_conflicting_scores_quarantined(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);(r/'data/days').mkdir(parents=True)
            m=dict(league='PL',home='A',away='B',kickoff='2026-11-29T18:00Z',score='2-1')
            (r/'data/days/a.json').write_text(json.dumps(dict(matches=[m,dict(m,score='0-1')])))
            hs,n=paper.history(r,NOW);self.assertEqual(hs,[]);self.assertEqual(n,1)

    def test_insufficient_or_stale_sports_history_abstains(self):
        m=paper.observe([doc()],SportsState(),REPORT,NOW)[0];self.assertIsNone(m['probabilities']);self.assertIsNone(paper.choose([m],'safe'))
        self.assertTrue(state().coverage('PL','A','B',NOW.date().toordinal()+100)['reasons'])

    def test_stale_future_estimated_or_wrong_book_quotes_excluded(self):
        for change in [lambda d:d.update(bookKey='other'),lambda d:d['matches'][0].update(est=True),lambda d:d['matches'][0].update(kickoff='2026-11-30T07:00Z'),lambda d:d['matches'][0].update(asOf='2026-11-29T08:00Z'),lambda d:d['matches'][0]['markets'][0].update(asOf='2026-11-30T09:00Z'),lambda d:d['matches'][0]['markets'][0].update(est=True),lambda d:d['matches'][0]['markets'][0].update(outcomes=[] )]:
            d=doc();change(d);self.assertEqual(paper.observe([d],state(),REPORT,NOW),[])

    def test_safe_and_algo_require_guarded_edge_and_distinct_games(self):
        a=paper.observe([doc()],state(),REPORT,NOW)[0];a['probabilities']=[.8,.1,.1]
        self.assertIsNotNone(paper.choose([a],'safe'))
        a['probabilities']=[.55,.25,.2];self.assertIsNone(paper.choose([a],'safe'))
        a['probabilities']=[.8,.1,.1];a['prices'][0]=1.5
        b=copy.deepcopy(a);b.update(matchId='b',home='C',away='D')
        self.assertEqual(len(paper.choose([a,b],'algo')['legs']),2)
        b['home']='A';self.assertIsNone(paper.choose([a,b],'algo'))

    def test_journal_immutable_predictions_paper_only_no_duplicate(self):
        a=paper.observe([doc()],state(),REPORT,NOW)[0];a['probabilities']=[.8,.1,.1]
        old=dict(records=[dict(id='old',status='won',probability=.6)])
        j=paper.append(old,[a],NOW,'report','scores');j2=paper.append(j,[a],NOW,'changed','changed')
        self.assertEqual(j,j2);self.assertEqual(old['records'],[dict(id='old',status='won',probability=.6)])
        self.assertEqual(j['records'][0],old['records'][0])
        for r in j['records'][1:]:self.assertEqual(r['mode'],'paper');self.assertFalse(r['realMoneyEnabled']);self.assertFalse(r['executionVerified'])

    def test_missing_quotes_retry_and_no_edge_records_no_pick(self):
        self.assertEqual(paper.append(dict(records=[]),[],NOW,'r','h')['records'],[])
        a=paper.observe([doc()],SportsState(),REPORT,NOW)[0]
        self.assertTrue(all(r['status']=='no_pick' and r['simulatedStake']==0 for r in paper.append(dict(records=[]),[a],NOW,'r','h')['records']))

    def test_settlement_final_only_and_forecast_unchanged(self):
        a=paper.observe([doc()],state(),REPORT,NOW)[0];a['probabilities']=[.8,.1,.1]
        r=paper.append(dict(records=[]),[a],NOW,'r','h')['records'][0];p=r['probability']
        score=dict(id='a',kickoff='2026-11-30T18:00Z',score='2-0',completed=True)
        self.assertEqual(paper.settle([r],[score],NOW)[0]['status'],'pending')
        later=datetime(2026,11,30,21,tzinfo=timezone.utc)
        self.assertEqual(paper.settle([r],[dict(score,completed=False,scoreStatus='live')],later)[0]['status'],'pending')
        self.assertEqual(paper.settle([r],[score],later)[0]['status'],'won');self.assertEqual(r['probability'],p)

if __name__=='__main__':unittest.main()
