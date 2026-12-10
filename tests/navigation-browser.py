"""QA : Tickets courts, Historique séparé et données locales inchangées."""
import copy,json
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
now='2026-12-06T08:00:00Z';day='2026-12-06'
leg=dict(matchId='next',sport='football',league='PL',home='Alpha',away='Bravo',kickoff='2026-12-06T20:00:00Z',date=day,code='1',label='Victoire Alpha',o=1.6,p=.8,bookKey='winamax_fr',asOf=now,quoteSource='api')
active=dict(id='safe-today',day=day,method='safe_context',sport='football',modelId='sports-context-v2',mode='paper',realMoneyEnabled=False,status='pending',simulatedStake=100,odds=1.6,probability=.8,legs=[leg])
old=dict(active,id='old-ticket',day='2026-12-05',method='tres_sur',modelId='old-model',status='lost',legs=[dict(leg,kickoff='2026-12-05T20:00Z',date='2026-12-05')])
started=dict(active,id='started-today',legs=[dict(leg,matchId='started',kickoff='2026-12-06T07:00Z')])
local={'2026-12-01':dict(createdAt='2026-12-01T08:00Z',odds=2.,prob=.6,legs=[dict(leg,kickoff='2026-12-01T20:00Z')])}
mode='normal'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=b.new_page(viewport={'width':390,'height':844});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.clock.install(time=datetime(2026,12,6,8,tzinfo=timezone.utc));page.add_init_script('if(!localStorage.getItem("cdj.proposals"))localStorage.setItem("cdj.proposals",'+json.dumps(json.dumps(local))+');')
    def route(r):
        u=urlparse(r.request.url)
        if u.hostname!='combi.test':r.fulfill(status=404,body='');return
        path=u.path.lstrip('/') or 'index.html';doc=None
        if path=='data/contextual-paper-v2.json':
            rows=[active,started]
            if mode=='empty':rows=[dict(active,status='no_pick',legs=[],odds=None,probability=None)]
            if mode=='yesterday':rows=[]
            doc=dict(records=rows)
        elif path=='data/tres-sur-tests.json':doc=dict(records=[old])
        elif path.endswith('-tests.json') or path in ['data/paper-tests-v2.json','data/sports-paper-v1.json']:doc=dict(records=[])
        if doc is not None:r.fulfill(status=200,content_type='application/json',body=json.dumps(doc));return
        file=ROOT/path
        if not file.is_file():r.fulfill(status=404,body='');return
        mime={'.html':'text/html','.js':'application/javascript','.css':'text/css','.json':'application/json','.png':'image/png'}.get(file.suffix,'application/octet-stream')
        r.fulfill(status=200,content_type=mime,body=file.read_bytes())
    page.route('**/*',route)
    page.goto('https://combi.test/tickets.html');page.locator('#todayTickets .tt-card').wait_for()
    assert page.locator('#todayTickets .tt-card').count()==1
    assert 'Alpha' in page.locator('#todayTickets').text_content()
    assert page.locator('#dailyTrends,#contextualStudy,#sportsStudy,#matchAnalyses,#todayBilan,#ticketsHistory,#realBets').count()==0
    page.locator('#aiToggle a.mc-btn').wait_for();assert 'filtre IA' in page.locator('#aiToggle').text_content();assert 'Lancer la collecte' in page.locator('#manualCollect').text_content()
    assert page.locator('form').count()==0
    assert page.locator('nav[aria-label="Pages"] a').count()==4
    before=page.evaluate('localStorage.getItem("cdj.proposals")')
    for w in [320,390,768,1280]:
        page.set_viewport_size({'width':w,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),('tickets',w)
        if w<640:
            ys=page.locator('nav[aria-label="Pages"] a').evaluate_all('(es)=>es.map(e=>e.getBoundingClientRect().top)');assert max(ys)-min(ys)<2
    page.clock.fast_forward(13*3600000);page.wait_for_function("document.getElementById('todayTickets').textContent.includes('Aucun ticket retenu à venir')");assert page.locator('#todayTickets .tt-card').count()==0
    page.clock.set_fixed_time(datetime(2026,12,6,8,tzinfo=timezone.utc));page.reload();page.locator('#todayTickets .tt-card').wait_for()
    page.locator('nav[aria-label="Pages"] a[href="historique.html"]').click();page.locator('#ticketsHistory .hist-list').wait_for()
    assert 'Très sûr' in page.locator('#ticketsHistory').text_content();assert 'Perdu' in page.locator('#ticketsHistory').text_content()
    assert page.locator('#todayTickets').count()==0
    assert 'Enregistrée avant match' in page.locator('#localProposals').text_content()
    assert page.evaluate('localStorage.getItem("cdj.proposals")')==before
    page.locator('button[data-hist="tres_sur"]').click();assert page.locator('#ticketsHistory .hist-list>li').count()==1
    for w in [320,390,768,1280]:
        page.set_viewport_size({'width':w,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),('history',w)
    page.goto('https://combi.test/');page.locator('#dailyTrends .trend-card').first.wait_for()
    assert page.locator('#todayTickets,#todayBilan,#realBets,#history').count()==0
    assert page.locator('#dailyTrends [data-trend-day]').count()==0
    mode='empty';page.goto('https://combi.test/tickets.html');page.wait_for_function("document.getElementById('todayTickets').textContent.includes('Aucun ticket retenu à venir')")
    assert page.locator('#todayTickets .tt-card').count()==0;assert 'Aucun ticket football retenu' in page.locator('#todayTickets').text_content()
    mode='yesterday';page.reload();page.wait_for_function("document.getElementById('todayTickets').textContent.includes('Aucun ticket retenu à venir')");assert page.locator('#todayTickets .tt-card').count()==0
    assert not errors,errors
    mode='normal';page.goto('https://combi.test/tickets.html');page.locator('#todayTickets .tt-card').wait_for();page.set_viewport_size({'width':390,'height':844});page.screenshot(path='/tmp/clear-tickets-mobile.png',full_page=True);b.close()
print('OK : Tickets à venir uniquement, historique et filtres, simulations conservées, aucune mise réelle, pas de retour aux tickets d’hier, navigation quatre onglets, huit vues.')
