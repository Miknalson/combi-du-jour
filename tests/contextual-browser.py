"""QA déterministe des nouveaux tickets ; aucune requête réseau ni mise réelle."""
import copy,json
from datetime import datetime,timezone,timedelta
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
now=datetime.now(timezone.utc);day=now.date().isoformat();kick=(now+timedelta(hours=6)).isoformat()
contexts=json.loads((ROOT/'data/match-analyses.json').read_text());snapshot=copy.deepcopy(next(iter(contexts['entries'].values())))
snapshot.update(id='context-browser',matchId='browser',matchIds=['browser'],home='Alpha',away='Bravo',kickoff=kick,generatedAt=now.isoformat(),prospective=True,refs=[],selectionUse='Contexte utilisé avant sélection.')
leg=dict(matchId='browser',sport='football',league='PL',home='Alpha',away='Bravo',kickoff=kick,date=day,code='1',label='Victoire Alpha',o=1.6,p=.8,bookKey='winamax_fr',asOf=now.isoformat(),quoteSource='api',contextSnapshot=snapshot)
record=dict(id='context-browser-ticket',day=day,method='safe_context',sport='football',modelId='sports-context-v2',mode='paper',realMoneyEnabled=False,status='pending',simulatedStake=100,odds=1.6,probability=.8,legs=[leg])
old=dict(record,id='legacy-browser-ticket',method='tres_sur',modelId='old-model')
current=dict(historyMatches=500,observations=[dict(home='Alpha',away='Bravo',prices=[1.6,4,6],probabilities=[.8,.1,.1],gates={'0':[],'2':['Actualité non vérifiée pour cette sélection précise']})])
mode='ticket'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=b.new_page(viewport={'width':390,'height':844});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    def route(r):
        u=urlparse(r.request.url)
        if u.hostname!='combi.test':r.fulfill(status=404,body='');return
        path=u.path.lstrip('/') or 'tickets.html';file=ROOT/path;doc=None
        if path=='data/contextual-paper-v2.json':
            rr=copy.deepcopy(record)
            if mode=='no_pick':rr.update(status='no_pick',legs=[],odds=None,probability=None,simulatedStake=0)
            doc=dict(records=[rr])
        elif path=='data/contextual-model-current.json':doc=current
        elif path=='data/tres-sur-tests.json':doc=dict(records=[old])
        elif path=='data/match-analyses.json':doc=dict(schemaVersion=1,entries={'browser':snapshot})
        if doc is not None:r.fulfill(status=200,content_type='application/json',body=json.dumps(doc));return
        if not file.is_file():r.fulfill(status=404,body='');return
        mime={'.html':'text/html','.js':'application/javascript','.css':'text/css','.json':'application/json','.png':'image/png'}.get(file.suffix,'application/octet-stream')
        r.fulfill(status=200,content_type=mime,body=file.read_bytes())
    page.route('**/*',route)
    for file in ['tickets.html','index.html']:
        page.goto('https://combi.test/'+file);page.locator('#contextualStudy h2').wait_for(state='attached');page.locator('#todayTickets .tt-card').wait_for(state='attached');page.locator('#todayTickets').evaluate('(e)=>{for(let p=e.parentElement;p;p=p.parentElement)if(p.tagName==="DETAILS")p.open=true;}')
        assert page.locator('#todayTickets .tt-card').count()==1
        assert 'Safe · contexte' in page.locator('#todayTickets').text_content()
        assert page.locator('#todayTickets form').count()==0
        assert 'Contexte figé ayant guidé ce ticket' in page.locator('#todayTickets').text_content()
        page.locator('#todayTickets .context-card').evaluate('(e)=>e.open=true')
        page.locator('#contextualStudy details').evaluate_all('(es)=>es.forEach(e=>e.open=true)')
        for w in [320,390,768,1280]:
            page.set_viewport_size({'width':w,'height':844})
            for selector in ['#contextualStudy','#todayTickets']:
                assert page.locator(selector).evaluate('(e)=>e.getBoundingClientRect().right<=innerWidth'),(file,w,selector)
            new=page.evaluate('document.documentElement.scrollWidth');base=page.evaluate("()=>{const es=['contextualStudy','todayTickets'].map(id=>document.getElementById(id));es.forEach(e=>e.hidden=true);const w=document.documentElement.scrollWidth;es.forEach(e=>e.hidden=false);return w;}")
            assert new<=max(w,base),(file,w,new,base)
        if file=='tickets.html':assert 'Très sûr' in page.locator('#ticketsHistory').text_content()
    mode='no_pick';page.goto('https://combi.test/tickets.html');page.wait_for_function("document.getElementById('todayTickets').textContent.includes('Aucun ticket football contextuel admissible')")
    assert page.locator('#todayTickets .tt-card').count()==0
    assert page.locator('#ticketsHistory').count()==1
    assert not errors,errors
    page.set_viewport_size({'width':390,'height':844});page.locator('#contextualStudy').screenshot(path='/tmp/contextual-model-qa.png');b.close()
print('OK : tickets guidés par contexte figé, aucune mise réelle, abstention explicite, historique préservé, huit vues mobiles/desktop.')
