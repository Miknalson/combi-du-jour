"""QA local des fiches ; toutes les requêtes sont interceptées, aucun pari placé."""
import json,copy
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=b.new_page(viewport={'width':390,'height':844});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  u=urlparse(r.request.url)
  if u.hostname!='combi.test':r.fulfill(status=404,body='');return
  path=u.path.lstrip('/') or 'index.html';f=ROOT/path
  if not f.is_file():r.fulfill(status=404,body='');return
  if path=='data/match-analyses.json':
   d=json.loads(f.read_text());template=next(iter(d['entries'].values()))
   for i in range(20):
    c=copy.deepcopy(template);c.update(id='context-older-test-'+str(i),kickoff='2026-10-01T10:00Z',home='Ancienne fiche '+str(i));d['entries']['test-'+str(i)]=c
   r.fulfill(status=200,content_type='application/json',body=json.dumps(d));return
  mime={'.html':'text/html','.js':'application/javascript','.css':'text/css','.json':'application/json','.png':'image/png'}.get(f.suffix,'application/octet-stream')
  r.fulfill(status=200,content_type=mime,body=f.read_bytes())
 page.route('**/*',route)
 for file in ['tickets.html','index.html']:
  page.goto('https://combi.test/'+file);page.locator('#matchAnalyses .context-card').first.wait_for(state='attached')
  page.locator('#matchAnalyses .context-card').first.evaluate('(e)=>e.open=true')
  text=page.locator('#matchAnalyses').text_content();assert 'Composition officielle non confirmée' in text;assert 'xG : non collectés' in text
  for w in [320,390,768,1280]:
   page.set_viewport_size({'width':w,'height':844})
   assert page.locator('#matchAnalyses').evaluate('(e)=>e.getBoundingClientRect().right<=innerWidth'),(file,w)
   current=page.evaluate('document.documentElement.scrollWidth');base=page.locator('#matchAnalyses').evaluate('(e)=>{const p=e.parentNode,n=e.nextSibling;e.remove();const w=document.documentElement.scrollWidth;p.insertBefore(e,n);return w;}')
   assert current<=max(w,base),(file,w,current,base)
  assert page.locator('#matchAnalyses form').count()==0
  assert page.locator('[data-context-more]').count()==1
  links=page.locator('.context-link')
  if links.count():
   href=links.first.get_attribute('href');page.goto('https://combi.test/'+file+href);page.wait_for_function('(id)=>document.getElementById(id)?.open',arg=href[1:])
 page.goto('https://combi.test/tickets.html#context-older-test-19');page.wait_for_function("document.getElementById('context-older-test-19')?.open")
 assert not errors,errors
 page.set_viewport_size({'width':390,'height':844});page.locator('#matchAnalyses .context-card').first.screenshot(path='/tmp/combi-match-analysis-mobile.png');b.close();print('OK : fiches, sources, liens depuis les tickets, huit vues, aucun formulaire réel ni erreur JS.')
