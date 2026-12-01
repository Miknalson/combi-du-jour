import sys,unittest,copy,json,tempfile
from pathlib import Path
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import match_context as C
import collect_match_history as H
NOW=datetime(2026,11,30,8,tzinfo=timezone.utc)
def row(home='A',away='B',score='2-1',day='2026-11-29',**extra):
 return dict(home=home,away=away,score=score,kickoff=day+'T15:00Z',league='PL',source='ESPN',sourceUrl='https://www.espn.com/a',aliases={'home':[home],'away':[away]},**extra)
def target():return dict(matchId='next',matchIds=['next'],home='A',away='B',league='PL',kickoff='2026-11-30T20:00Z',refs=[dict(id='paper',method='safe',createdAt='2026-11-30T06:00Z')])
def event(score=2.0,period=2):
 return dict(id='123',date='2026-11-29T15:00Z',league=dict(slug='eng.1'),competitions=[dict(date='2026-11-29T15:00Z',status=dict(period=period,type=dict(completed=True,name='STATUS_FULL_TIME')),competitors=[dict(homeAway='home',score=dict(value=score),team=dict(displayName='A',shortDisplayName='A',name='A')),dict(homeAway='away',score=dict(value=1.),team=dict(displayName='B',shortDisplayName='B',name='B'))])])
class ContextTests(unittest.TestCase):
 def test_no_current_fixture_or_future_results_in_form(self):
  ms=[row(),row(day='2026-11-30',score='9-0'),row(day='2026-12-01',score='20-0')]
  c=C.build(target(),ms,{},NOW);self.assertEqual(c['homeAnalysis']['form']['matches'],1);self.assertEqual(c['homeAnalysis']['form']['goalsFor'],2)
  self.assertTrue(c['prospective']);self.assertFalse(c['realMoneyEnabled']);self.assertIsNone(c['probabilityAdjustment'])
 def test_duplicates_count_once_conflicts_quarantined(self):
  a=row();b=copy.deepcopy(a);b['source']='Historique de l’application'
  rs,n=C.history_for('A',[a,b],NOW);self.assertEqual(len(rs),1);self.assertEqual(n,0)
  b['score']='1-2';rs,n=C.history_for('A',[a,b],NOW);self.assertEqual(rs,[]);self.assertEqual(n,1)
 def test_aliases_do_not_duplicate_same_fixture(self):
  a=row(away='Olympiakos Piraeus');b=row(away='Olympiacos');a['source']='Historique de l’application'
  rs,n=C.history_for('A',[a,b],NOW);self.assertEqual(len(rs),1);self.assertEqual(n,0)
  b=row(away='Different opponent');rs,n=C.history_for('A',[a,b],NOW);self.assertEqual(rs,[]);self.assertEqual(n,1)
 def test_venue_and_rest_are_real_not_mixed(self):
  m=[row(),row(home='C',away='A',score='1-0',day='2026-11-25'),row(day='2026-11-20',neutral=True)]
  c=C.team_context('A',m,NOW,'home','PL');self.assertEqual(c['venueForm']['matches'],1);self.assertEqual(c['form']['matches'],3);self.assertEqual(c['restHours'],17)
 def test_opponent_strength_uses_only_earlier_results(self):
  ms=[row(home='A',away='B',day='2026-11-20')]+[row(home='B',away='C',day=f'2026-11-{d:02d}') for d in range(10,15)]
  a=C.team_context('A',ms,NOW,'home','PL')['lastFive'][0]['opponentBeforeMatch'];ms.append(row(home='B',away='D',score='0-9',day='2026-11-29'))
  b=C.team_context('A',ms,NOW,'home','PL')['lastFive'][0]['opponentBeforeMatch'];self.assertEqual(a,b);self.assertEqual(a['ppg'],3)
 def test_unknown_news_not_safe_and_doubt_is_visible(self):
  c=C.build(target(),[row()],{},NOW);self.assertFalse(c['news']['usable']);self.assertEqual(c['status'],'incomplète')
  n={'days':{'2026-11-30':{'checks':{'k':dict(home='A',away='B',checkedAt='2026-11-30T07:00Z',sources=['https://club.example/news'],verdict='douteux',reason='Titulaire absent',absents=['Joueur'],pick='Victoire A')}}}}
  c=C.build(target(),[row()],n,NOW);self.assertEqual(c['status'],'réserves');self.assertIn('Titulaire absent',' '.join(c['warnings']));self.assertFalse(c['news']['officialLineup'])
  n['days']['2026-11-30']['checks']['k']['sources']=['javascript:alert(1)'];self.assertFalse(C.build(target(),[],n,NOW)['news']['usable'])
 def test_retrospective_is_explicit(self):
  c=C.build(target(),[row()],{},datetime(2026,12,1,1,tzinfo=timezone.utc));self.assertFalse(c['prospective'])
 def test_espn_float_scores_parsed_but_no_extra_time_or_fraction(self):
  self.assertEqual(H.normalized_events({'events':[event()]},'https://example.org',NOW)[0]['score'],'2-1')
  self.assertEqual(H.normalized_events({'events':[event(period=3),event(score=2.5)]},'https://example.org',NOW),[])
 def test_append_context_does_not_change_tickets_and_freezes_pre_match(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);(root/'data/days').mkdir(parents=True);(root/'data/sports').mkdir()
   r=dict(id='old',method='safe',createdAt='2026-11-30T06:00Z',legs=[dict(target(),id='next',matchId='next',sport='football')])
   p=root/'data/tres-sur-tests.json';before=json.dumps({'records':[r]});p.write_text(before)
   a=C.save_contexts(root,[row()],NOW);b=C.save_contexts(root,[row()],NOW+timedelta(minutes=1))
   self.assertEqual(next(iter(a['entries'].values())),next(iter(b['entries'].values())))
   c=C.save_contexts(root,[row(score='0-1')],NOW+timedelta(days=1));self.assertEqual(a['entries'],c['entries']);self.assertEqual(p.read_text(),before)
 def test_archived_real_prices_not_estimated_or_post_kickoff(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);(root/'data/days').mkdir(parents=True);(root/'data/sports').mkdir()
   m=target();own=dict(bookKey='winamax_fr',quoteSource='oddspapi',asOf='2026-11-30T06:00Z',o1=2.1,oX=3.5,o2=3.,ou={'2.5':dict(o=1.8,u=1.9)})
   path=root/'data/days/2026-11-30.json';path.write_text(json.dumps({'matches':[dict(m,mine=own)]}))
   rs=C.markets_for(root,m,NOW);self.assertEqual(len(rs),5);self.assertTrue(all(not r['fresh'] for r in rs))
   own['quoteSource']='estimate';path.write_text(json.dumps({'matches':[dict(m,mine=own)]}));self.assertEqual(C.markets_for(root,m,NOW),[])
 def test_no_network_by_default_and_cache_budget_is_bounded(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);(root/'data/days').mkdir(parents=True)
   m=target();p=root/'data/days/2026-11-30.json';p.write_text(json.dumps({'matches':[m]}))
   cat=dict(sports=[dict(leagues=[dict(teams=[dict(team=dict(id='1',displayName='A')),dict(team=dict(id='2',displayName='B'))])])])
   with patch.object(H,'fetch',return_value=cat) as f:
    H.collect(root,NOW,False);self.assertEqual(f.call_count,0)
    H.collect(root,NOW,True,1);self.assertEqual(f.call_count,1)
   cache=json.loads((root/'data/match-history.json').read_text());self.assertEqual(cache['budget']['requests'],1)
if __name__=='__main__':unittest.main()
