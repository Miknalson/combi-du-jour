#!/usr/bin/env python3
"""Run the frozen collector, retry transient reads, retain calendar metadata on failure."""
import datetime as dt
import json
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
import update_sports as collector
import check_quotes as health


def retry_get(get, path, **params):
    for attempt in range(3):
        try:
            return get(path, **params)
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
            try:
                delay = float(exc.headers.get('Retry-After', 2 ** attempt))
            except (AttributeError, TypeError, ValueError):
                delay = 2 ** attempt
            if delay > 10:
                raise
            time.sleep(max(0, delay))
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def run():
    root = collector.ROOT
    try:
        ledger=json.loads((root.parent/'quote-budget.json').read_text())
        today=dt.datetime.now(dt.timezone.utc).astimezone(collector.api.PARIS).strftime('%Y-%m-%d')
        if ledger.get('day')==today and ledger.get('dailyAllowance',0)>0 and ledger.get('spent',0)>=ledger['dailyAllowance']:
            print('Budget de cotes du jour déjà utilisé. Relevés et horodatages existants conservés.')
            return 0
    except (OSError,ValueError,KeyError,TypeError):
        pass
    originals = {}
    for sport in collector.SPORTS:
        try:
            originals[sport] = json.loads((root / (sport + '.json')).read_text())
        except (OSError, ValueError):
            pass
    previous = collector.api.get
    previous_budget = collector.api.credits_budget
    def remaining_budget(now, *args, **kwargs):
        budget, left = previous_budget(now, *args, **kwargs)
        try:
            plan=json.loads((root.parent/'quote-budget.json').read_text())
            if plan.get('day')==now.astimezone(collector.api.PARIS).strftime('%Y-%m-%d'):
                budget=min(budget,max(0,plan.get('dailyAllowance',budget)-plan.get('spent',0)))
        except (OSError,ValueError,TypeError):pass
        return budget,left
    collector.api.credits_budget=remaining_budget
    request_costs = {}
    metadata_cache = {}
    daily_budget = [None]
    deferred = [0]
    def fetch(path, **params):
        # Market inventory reads must not consume the tiny allowance reserved for prices.
        # The frozen collector already treats unavailable inventory as unknown and checks
        # the actual bookmaker prices instead. Never invent a bookmaker/market response.
        key = (path, tuple(sorted(params.items())))
        if path.endswith('/markets'):
            if key in metadata_cache:
                return metadata_cache[key]
            if daily_budget[0] is not None and daily_budget[0] <= 3:
                deferred[0] += 1
                raise HTTPError('inventory-deferred', 429, 'Inventory deferred within quote budget', {'Retry-After':'11'}, None)
        before = collector.api.credits_left
        result = retry_get(previous, path, **params)
        after = collector.api.credits_left
        kind = 'market_inventory' if path.endswith('/markets') else 'prices' if path.endswith('/odds') else 'calendar' if path.endswith('/events') else 'catalog'
        cost = max(0, int(float(before))-int(float(after))) if before is not None and after is not None else 0
        request_costs[kind] = request_costs.get(kind, 0) + cost
        if path == '/sports':
            daily_budget[0] = collector.api.credits_budget(dt.datetime.now(dt.timezone.utc))[0]
        if path.endswith('/markets'):
            metadata_cache[key] = result
        return result
    collector.api.get = fetch
    error = None
    exit_code = 0
    try:
        collector.main()
    except SystemExit as exc:
        exit_code = int(exc.code or 0)
        if exit_code:
            error = exc.__context__ or exc
    except Exception as exc:
        exit_code, error = 1, exc
    finally:
        collector.api.get = previous
        collector.api.credits_budget = previous_budget
    now = dt.datetime.now(dt.timezone.utc)
    rows = []
    for sport in collector.SPORTS:
        path = root / (sport + '.json')
        try:
            doc = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        old = originals.get(sport, {})
        # Relevé OddsPapi (basket, tennis) du jour gardé quand The Odds API n'a rien (quota, compétition « inactive ») : avant le 29/11/2026, le tennis était effacé.
        if not doc.get('matches') and (doc.get('status')=='quota' or str(old.get('source','')).startswith('OddsPapi')) and old.get('status')=='ok' and any(0<=(now-dt.datetime.fromisoformat(m['asOf'].replace('Z','+00:00'))).total_seconds()<=86400 and dt.datetime.fromisoformat(m['kickoff'].replace('Z','+00:00'))>now for m in old.get('matches',[]) if m.get('asOf') and m.get('kickoff')):
            doc={**old,'partial':True,'collectionDeferred':'quota','lastAttemptAt':now.isoformat()}
            path.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n')
        if not doc.get('matches'):
            old = originals.get(sport, {})
            # Retain only event metadata, never relabel an old quote as fresh.
            fixtures = []
            for event in old.get('fixtures', []) + old.get('matches', []):
                try:
                    if dt.datetime.fromisoformat(event['kickoff'].replace('Z', '+00:00')) <= now:
                        continue
                    fixtures.append({k: event[k] for k in ['id','sportKey','league','leagueCode','home','away','kickoff','gender'] if k in event})
                except (KeyError, ValueError, TypeError):
                    continue
            if fixtures:
                doc['fixtures'] = list({(m['home'],m['away'],m['kickoff']):m for m in fixtures + doc.get('fixtures',[])}.values())
                if not doc.get('calendarStatus'):doc['calendarStatus'] = 'cached'
                path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n')
        rows.append({'sport':sport,'status':doc['status'],'matches':len(doc.get('matches',[])),'updatedAt':doc.get('updatedAt'),'partial':bool(doc.get('partial'))})
    result = {'updatedAt':now.isoformat(),'stage':'collection','sports':rows,'requestCredits':request_costs,'deferredMarketInventories':deferred[0],'creditsRemaining':int(float(collector.api.credits_left)) if collector.api.credits_left is not None else None}
    if error:
        result.update(health.error_info(error))
        result['errorType'] = type(error).__name__
        result['message'] = health.MESSAGES[result['status']]
    else:
        result['status'] = 'partial' if any(r['status'] in ['quota','unavailable'] or r['partial'] for r in rows) else 'ok'
        result['message'] = 'Collecte partielle : certains sports ou compétitions n’ont pas de cotes disponibles dans le budget de requêtes.' if result['status']=='partial' else 'Collecte des cotes terminée.'
    try:
        plan=json.loads((root.parent/'quote-budget.json').read_text())
        if plan.get('day')==now.astimezone(collector.api.PARIS).strftime('%Y-%m-%d'):
            plan['spent']=plan.get('spent',0)+sum(request_costs.values());plan['updatedAt']=now.isoformat()
            (root.parent/'quote-budget.json').write_text(json.dumps(plan,indent=2)+'\n')
    except (OSError,ValueError,TypeError):pass
    (root.parent/'collection-health.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    print(result['message'])
    if result.get('providerCode'):
        print('Code fournisseur :',result['providerCode'])
    if result.get('errorType'):
        print('Type d’erreur :',result['errorType'])
    return exit_code

if __name__ == '__main__':
    raise SystemExit(run())
