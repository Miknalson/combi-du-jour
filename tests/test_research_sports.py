import sys
from pathlib import Path
import unittest
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import research_model as base
import research_sports as research
from sports_probability import SportsState, probabilities

class ChronologyTests(unittest.TestCase):
    def test_daily_engine_matches_historical_engine(self):
        rows=[dict(Date=pd.Timestamp('2020-01-01'),leagueCode='PL',HomeTeam='A',AwayTeam='B',FTHG=2,FTAG=0),dict(Date=pd.Timestamp('2020-01-01'),leagueCode='PL',HomeTeam='C',AwayTeam='D',FTHG=0,FTAG=1),dict(Date=pd.Timestamp('2020-01-10'),leagueCode='PL',HomeTeam='A',AwayTeam='D',FTHG=1,FTAG=1)]
        frame=pd.DataFrame(rows);expected=base.rolling_goals(frame);state=SportsState();actual=[]
        for date,group in frame.groupby('Date'):
            day=date.toordinal()
            for r in group.itertuples():actual.append(state.lambdas(r.leagueCode,r.HomeTeam,r.AwayTeam,day))
            for r in group.itertuples():state.update(r.leagueCode,r.HomeTeam,r.AwayTeam,day,r.FTHG,r.FTAG)
        np.testing.assert_allclose(actual,expected,rtol=1e-12)
        theta=[.71,-.16,.06];rates=np.array(actual)
        np.testing.assert_allclose([probabilities(x,-.04,theta) for x in rates],base.calibrate(base.dixon_coles(rates,-.04),theta),rtol=1e-12)

    def test_final_labels_cannot_select_or_fit_model(self):
        rng=np.random.default_rng(7);rates=rng.uniform(.2,3,(150,2));y=rng.integers(0,3,150);train=np.arange(150)<80;valid=(np.arange(150)>=80)&(np.arange(150)<120)
        a=research.fit_model(rates,y,train,valid);changed=y.copy();changed[120:]=(changed[120:]+1)%3;b=research.fit_model(rates,changed,train,valid)
        self.assertEqual(a[0],b[0]);self.assertEqual(a[2],b[2]);np.testing.assert_array_equal(a[1][:120],b[1][:120])

    def test_no_tickets_is_not_a_profitable_result(self):
        frame=pd.DataFrame([dict(Date=pd.Timestamp('2024-01-01'),home_open=1.5,draw_open=4.,away_open=7.,outcome=0)])
        r=research.rules(frame,np.array([[.5,.3,.2]]),'safe');self.assertEqual(r['tickets'],0);self.assertIsNone(r['roi']);self.assertFalse(r['profitableEvidence'])

if __name__=='__main__':unittest.main()
