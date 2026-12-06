import copy,json,sys,tempfile,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import daily_trends as T
import contextual_paper as P

ROOT=Path(__file__).resolve().parents[1];NOW=datetime(2026,12,6,8,tzinfo=timezone.utc)
REPORT=json.loads((ROOT/'data/contextual-model-report.json').read_text())

def match(id='next',league='PL',home='Alpha',away='Bravo'):
    return dict(id=id,sport='football',league=league,home=home,away=away,kickoff='2026-12-06T20:00Z')

def history():
    out=[]
    for team in ['Alpha','Bravo']:
        for i,day in enumerate(['2026-11-01','2026-11-08','2026-11-15','2026-11-22','2026-11-29','2026-12-02']):
            h,a=(team,'Other'+str(i)) if i%2==0 else ('Other'+str(i),team)
            out.append(dict(id=team+str(i),home=h,away=a,league='PL',kickoff=day+'T15:00Z',score='2-0' if i%2==0 else '0-2',scoreUpdatedAt='2026-12-05T07:00Z'))
    return out+[dict(out[0],id='f'+str(i),home='Fill'+str(i),away='Else'+str(i)) for i in range(25)]

def setup(root,ms=None):
    (root/'data/days').mkdir(parents=True);(root/'data/sports').mkdir()
    P.write(root/'data/days/2026-12-06.json',dict(matches=ms if ms is not None else [match()]))
    P.write(root/'data/days/2026-12-05.json',dict(matches=history()))
    P.write(root/'data/contextual-model-report.json',REPORT)
    P.write(root/'data/contextual-paper-v2.json',dict(records=[]))


class TrendTests(unittest.TestCase):
    def test_calendar_complete_even_without_odds_or_sporting_coverage(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);setup(r,[match(),match('u','UKR','Other A','Other B')]);out=T.generate(r,NOW)
            self.assertEqual(len(out['entries']),2)
            vals=list(out['entries'].values());self.assertEqual(vals[0]['source'],'sporting_model');self.assertEqual(vals[1]['source'],'unavailable')
            self.assertTrue(all(not e['ticket']['retained'] for e in vals));self.assertFalse(out['realMoneyEnabled'])

    def test_sporting_trend_independent_of_odds_and_ticket_context(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);setup(r);a=next(iter(T.generate(r,NOW)['entries'].values()))
            P.write(r/'data/days/2026-12-06.json',dict(matches=[dict(match(),o1=1.1,oX=9.,o2=20.)]))
            b=next(iter(T.generate(r,NOW+timedelta(minutes=1))['entries'].values()))
            self.assertEqual(a['probabilities'],b['probabilities']);self.assertNotEqual(a['marketProbabilities'],b['marketProbabilities']);self.assertFalse(b['news']['usable']);self.assertFalse(b['ticket']['retained'])

    def test_calendar_fallback_never_claims_verified_winamax_price(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);setup(r,[dict(match(league='UKR'),o1=1.6,oX=4.,o2=6.)]);e=next(iter(T.generate(r,NOW)['entries'].values()))
            self.assertEqual(e['source'],'calendar_only');self.assertIsNone(e['probabilities']);self.assertEqual(e['quote']['source'],'calendar_unverified');self.assertFalse(e['quote']['fresh']);self.assertIsNone(e['quote']['asOf'])

    def test_verified_market_fallback_can_be_stale_but_future_or_personal_quotes_rejected(self):
        m=match(league='UKR');g=dict(family='h2h',unit='match',bookKey='winamax_fr',asOf='2026-12-05T08:00Z',outcomes=[dict(code=k,odds=v) for k,v in zip(['1','X','2'],[1.6,4.,6.])]);doc=dict(bookKey='winamax_fr',matches=[dict(m,bookKey='winamax_fr',markets=[g])])
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);q=T.quote_for(r,m,[doc],NOW);self.assertEqual(q['source'],'winamax_api');self.assertFalse(q['fresh']);self.assertEqual(q['asOf'],g['asOf'])
            for change in [lambda d:d.update(bookKey='other'),lambda d:d['matches'][0]['markets'][0].update(quoteSource='user'),lambda d:d['matches'][0]['markets'][0].update(est=True),lambda d:d['matches'][0]['markets'][0].update(asOf='2026-12-06T09:00Z'),lambda d:d['matches'][0]['markets'][0].update(unit='half')]:
                d=copy.deepcopy(doc);change(d);self.assertIsNone(T.quote_for(r,m,[d],NOW))

    def test_forecast_frozen_after_kickoff_and_no_retrospective_reconstruction(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);setup(r);a=T.generate(r,NOW)['entries'];P.write(r/'data/days/2026-12-06.json',dict(matches=[dict(match(),score='0-9',completed=True)]))
            b=T.generate(r,NOW+timedelta(hours=14))['entries'];self.assertEqual(a,b)
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);setup(r)
            with patch.object(T,'predict',side_effect=AssertionError('no retrospective prediction')):out=T.generate(r,NOW+timedelta(hours=14))
            e=next(iter(out['entries'].values()));self.assertFalse(e['prospective']);self.assertIsNone(e['probabilities']);self.assertEqual(e['source'],'unavailable')

    def test_existing_journals_untouched_and_retention_only_from_actual_ticket(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);setup(r);p=r/'data/contextual-paper-v2.json';P.write(p,dict(records=[dict(id='real-record',method='safe_context',createdAt=NOW.isoformat(),status='pending',legs=[dict(match(),matchId='next')])]))
            old=r/'data/tres-sur-tests.json';old.write_text('{"records": [{"id": "old", "probability": 0.6}]}');before=[p.read_bytes(),old.read_bytes()]
            e=next(iter(T.generate(r,NOW)['entries'].values()));self.assertTrue(e['ticket']['retained']);self.assertEqual(e['ticket']['records'][0]['id'],'real-record');self.assertEqual([p.read_bytes(),old.read_bytes()],before)

    def test_future_scores_do_not_change_today_probability(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);setup(r);a=next(iter(T.generate(r,NOW)['entries'].values()))
            P.write(r/'data/days/future.json',dict(matches=[dict(history()[0],kickoff='2026-12-07T08:00Z',score='20-0')]))
            b=next(iter(T.generate(r,NOW)['entries'].values()));self.assertEqual(a['probabilities'],b['probabilities'])

    def test_unchanged_data_does_not_create_spurious_revisions(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);setup(r);rows=history()
            for m in rows:m.pop('scoreUpdatedAt')
            P.write(r/'data/days/2026-12-05.json',dict(matches=rows));a=T.generate(r,NOW)['entries'];b=T.generate(r,NOW+timedelta(minutes=1))['entries'];self.assertEqual(a,b)

    def test_missing_model_uses_explicit_fallback_and_fixture_sources_are_deduplicated(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);setup(r,[dict(match(),o1=1.6,oX=4.,o2=6.)]);(r/'data/contextual-model-report.json').unlink();P.write(r/'data/sports/football.json',dict(matches=[match('other-id')]))
            with patch.object(T,'predict',side_effect=AssertionError('missing model')):out=T.generate(r,NOW)
            self.assertEqual(len(out['entries']),1);self.assertEqual(next(iter(out['entries'].values()))['source'],'calendar_only')


if __name__=='__main__':unittest.main()
