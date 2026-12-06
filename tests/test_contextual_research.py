import sys,unittest
from pathlib import Path
import json
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import research_contextual as R
import contextual_probability as M
REPORT=json.loads((Path(__file__).resolve().parents[1]/'data/contextual-model-report.json').read_text())

class ChronologyTests(unittest.TestCase):
    def test_fit_does_not_read_final_test_labels(self):
        rng=np.random.default_rng(42);x=rng.normal(size=(90,6));p=rng.dirichlet([3,2,2],90);y=rng.integers(0,3,90)
        train=np.arange(90)<50;valid=(np.arange(90)>=50)&(np.arange(90)<70)
        a,_=R.fit(x,p,y,train,valid);y[70:]=(y[70:]+1)%3;b,_=R.fit(x,p,y,train,valid)
        self.assertEqual(a,b)

    def test_future_results_cannot_change_earlier_features_or_probabilities(self):
        frame=pd.DataFrame([dict(Date=pd.Timestamp('2020-01-01'),leagueCode='PL',HomeTeam='Alpha',AwayTeam='Bravo',FTHG=2,FTAG=0),dict(Date=pd.Timestamp('2020-01-08'),leagueCode='PL',HomeTeam='Alpha',AwayTeam='Bravo',FTHG=1,FTAG=1),dict(Date=pd.Timestamp('2020-01-15'),leagueCode='PL',HomeTeam='Alpha',AwayTeam='Bravo',FTHG=0,FTAG=1)])
        x,p,_=R.matrix(frame,REPORT['baseParameters']);frame.loc[2,'FTHG']=20;xx,pp,_=R.matrix(frame,REPORT['baseParameters'])
        np.testing.assert_array_equal(x,xx);np.testing.assert_array_equal(p,pp)
        state=M.ContextState();day=pd.Timestamp('2020-01-01').toordinal();state.update('PL','Alpha','Bravo',day,2,0)
        live,features=M.predict(state,'PL','Alpha','Bravo',day+7,REPORT)
        expected=R.apply(p[1:2],x[1:2],REPORT['coefficients'])[0]
        np.testing.assert_allclose(live,expected,rtol=1e-12);np.testing.assert_allclose(features,x[1])


if __name__=='__main__':unittest.main()
