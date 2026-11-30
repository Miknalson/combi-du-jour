"""Contrôle local de l'étude sportive, sans réseau ni formulaire de mise réelle."""
from pathlib import Path
from urllib.parse import urlparse
import json
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=b.new_page(viewport={'width':390,'height':844})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    def route(r):
        url=urlparse(r.request.url)
        if url.hostname!='combi.test':r.fulfill(status=404,body='');return
        path=url.path.lstrip('/') or 'index.html';f=ROOT/path
        if path=='data/sports-paper-v1.json':
            leg=dict(matchId='browser-only',sport='football',date='2026-11-30',league='PL',home='Fixture A',away='Fixture B',kickoff='2026-11-30T22:00Z',asOf='2026-11-30T07:50Z',code='1',label='Victoire Fixture A',o=1.8,p=.8,est=False,bookKey='winamax_fr')
            record=dict(id='browser-safe',day='2026-11-30',method='safe_sport',sport='football',modelId='sports-goals-v1',mode='paper',status='pending',odds=1.8,probability=.8,simulatedStake=100,legs=[leg])
            r.fulfill(status=200,content_type='application/json',body=json.dumps(dict(records=[record])));return
        if not f.is_file():r.fulfill(status=404,body='');return
        mime={'.html':'text/html','.js':'application/javascript','.css':'text/css','.json':'application/json','.png':'image/png'}.get(f.suffix,'application/octet-stream')
        r.fulfill(status=200,content_type=mime,body=f.read_bytes())
    page.route('**/*',route)
    for path in ['tickets.html','index.html']:
        page.goto('https://combi.test/'+path)
        page.locator('#sportsStudy').evaluate('(e)=>{for(let p=e.parentElement;p;p=p.parentElement)if(p.tagName==="DETAILS")p.open=true;}')
        page.locator('#sportsStudy h2').wait_for(state='attached')
        page.locator('#sportsStudy details').evaluate('(e)=>e.open=true')
        assert 'pas des cotes Winamax exécutées' in page.locator('#sportsStudy').text_content()
        assert page.locator('#sportsStudy form').count()==0
        card=page.locator('.tt-card').filter(has_text='Safe sportif (test)');card.wait_for(state='attached');assert card.locator('form').count()==0
        assert 'mise fictive uniquement' in card.text_content()
        for width in [320,390,768,1280]:
            page.set_viewport_size({'width':width,'height':844})
            assert page.locator('#sportsStudy').evaluate('(e)=>e.getBoundingClientRect().right<=innerWidth'),(path,width)
            with_study=page.evaluate('document.documentElement.scrollWidth')
            baseline=page.locator('#sportsStudy').evaluate('(e)=>{const next=e.nextSibling,parent=e.parentElement;e.remove();const width=document.documentElement.scrollWidth;parent.insertBefore(e,next);return width;}')
            assert with_study<=max(width,baseline),(path,width,with_study,baseline)
    assert not errors,errors
    page.set_viewport_size({'width':390,'height':844})
    page.locator('#sportsStudy').screenshot(path='/tmp/combi-sports-study-mobile.png')
    print('OK : Analyse et Tickets, 8 vues sans débordement supplémentaire, rapport et absence de mise réelle, aucune erreur JS.')
    b.close()
