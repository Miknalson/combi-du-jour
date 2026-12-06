"""QA locale : liste quotidienne, filtres, archives et séparation des tickets."""
import json
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
DATA=json.loads((ROOT/'data/trends/2026-12-06.json').read_text());TOTAL=len(DATA['entries']);MODELS=sum(e['source']=='sporting_model' for e in DATA['entries'].values())
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=b.new_page(viewport={'width':390,'height':844});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.clock.install(time=__import__('datetime').datetime(2026,12,6,8,tzinfo=__import__('datetime').timezone.utc))
    def route(r):
        u=urlparse(r.request.url)
        if u.hostname!='combi.test':r.fulfill(status=404,body='');return
        file=ROOT/(u.path.lstrip('/') or 'index.html')
        if not file.is_file():r.fulfill(status=404,body='');return
        mime={'.html':'text/html','.js':'application/javascript','.css':'text/css','.json':'application/json','.png':'image/png'}.get(file.suffix,'application/octet-stream')
        r.fulfill(status=200,content_type=mime,body=file.read_bytes())
    page.route('**/*',route)
    for file in ['index.html','historique.html']:
        page.goto('https://combi.test/'+file);page.locator('#dailyTrends').evaluate('(e)=>{for(let p=e.parentElement;p;p=p.parentElement)if(p.tagName==="DETAILS")p.open=true;}');page.locator('#dailyTrends .trend-card').first.wait_for()
        assert page.locator('#dailyTrends .trend-card').count()==20
        assert str(TOTAL)+' matchs du calendrier' in page.locator('.trend-count').text_content()
        assert str(MODELS)+' tendances sportives' in page.locator('.trend-count').text_content()
        assert page.locator('#dailyTrends form').count()==0
        page.locator('[data-trend-search]').fill('Milan');assert page.locator('#dailyTrends .trend-card').count()==1
        assert 'Tendance sportive' in page.locator('#dailyTrends .trend-card').text_content()
        page.locator('#dailyTrends .trend-card details').evaluate('(e)=>e.open=true')
        assert 'Hors ticket' in page.locator('#dailyTrends').text_content()
        for w in [320,390,768,1280]:
            page.set_viewport_size({'width':w,'height':844});assert page.locator('#dailyTrends').evaluate('(e)=>e.getBoundingClientRect().right<=innerWidth'),(file,w)
            current=page.evaluate('document.documentElement.scrollWidth');base=page.locator('#dailyTrends').evaluate('(e)=>{e.hidden=true;const w=document.documentElement.scrollWidth;e.hidden=false;return w;}');assert current<=max(w,base),(file,w,current,base)
        page.locator('[data-trend-search]').fill('');page.locator('[data-trend-league]').select_option('UKR');assert page.locator('#dailyTrends .trend-card').count()>0
        assert 'Analyse sportive indisponible' in page.locator('#dailyTrends').text_content()
        page.locator('[data-trend-league]').select_option('')
        while page.locator('[data-trend-more]').count():page.locator('[data-trend-more]').click()
        assert page.locator('#dailyTrends .trend-card').count()==TOTAL
        if file=='historique.html':
            page.locator('[data-trend-day]').fill('2026-10-01');page.locator('[data-trend-day]').dispatch_event('change');page.wait_for_function("document.querySelector('[data-trend-results]').textContent.includes('Aucune tendance enregistrée')")
            assert page.locator('#dailyTrends .trend-card').count()==0
        else:assert page.locator('[data-trend-day]').count()==0
        assert page.locator('#todayTickets').count()==0
    assert not errors,errors
    page.goto('https://combi.test/');page.locator('#dailyTrends .trend-card').first.wait_for();page.set_viewport_size({'width':390,'height':844});page.locator('#dailyTrends .trend-card').first.screenshot(path='/tmp/daily-trend-mobile.png');b.close()
print('OK : 61 matchs, sources distinctes, recherche, championnat, pagination, archive manquante, huit vues, aucun formulaire réel.')
