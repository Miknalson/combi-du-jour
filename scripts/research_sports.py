#!/usr/bin/env python3
"""Étude séparée du modèle sportif, sélection sur validation, test exploratoire figé."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
import research_model as baseline
from sports_probability import VERSION


def drawdown(tickets):
    balance = peak = worst = 0.
    for t in tickets:
        balance += t['net']; peak = max(peak, balance); worst = max(worst, peak-balance)
    return worst


def rules(df, p, method):
    """Même logique que le mode fictif : Safe simple, Algo double, avantage prudent."""
    from itertools import combinations
    tickets = []
    for day, part in df.groupby(df.Date.dt.strftime('%Y-%m-%d'), sort=True):
        options = []
        for i, row in part.iterrows():
            for side, price in enumerate([row.home_open, row.draw_open, row.away_open]):
                prob = float(p[i, side]); guarded = max(0, prob-.03)
                if side == 1 or prob < (.60 if method == 'safe' else .55) or not 1.10 <= price <= 3 or guarded*price-1 < .05:
                    continue
                options.append(dict(i=i, side=side, odds=float(price), p=prob, guarded=guarded))
        choices = ((x,) for x in options) if method == 'safe' else combinations(options, 2)
        best = None
        for legs in choices:
            if len({x['i'] for x in legs}) < len(legs): continue
            odds = float(np.prod([x['odds'] for x in legs])); probability = float(np.prod([x['p'] for x in legs])); guarded = float(np.prod([x['guarded'] for x in legs]))
            lo, hi = (1.5, 2.) if method == 'safe' else (2., 3.)
            if not lo <= odds <= hi or probability < (.60 if method == 'safe' else .50) or guarded*odds-1 < .05: continue
            rank = (guarded*odds-1, probability)
            if best is None or rank > best[0]: best = (rank, legs, odds, probability)
        if best:
            _, legs, odds, probability = best
            won = all(int(df.loc[x['i'], 'outcome']) == x['side'] for x in legs)
            tickets.append(dict(date=day, odds=odds, probability=probability, won=won, net=odds-1 if won else -1))
    result = baseline.summarise(tickets)
    result['drawdownUnits'] = drawdown(tickets)
    result['profitableEvidence'] = False  # prix moyens, jamais validation Winamax
    return result


def fit_model(lambdas, y, train, valid):
    # Rho et calibration appris uniquement sur la première période, sans aucune cote.
    rho = min([-.12, -.08, -.04, 0.], key=lambda r: baseline.logloss(baseline.dixon_coles(lambdas[train], r), y[train]))
    raw = baseline.dixon_coles(lambdas, rho)
    fit = minimize(lambda t: baseline.logloss(baseline.calibrate(raw[train], t), y[train])+.001*((t[0]-1)**2+t[1]**2+t[2]**2), [1.,0.,0.], method='L-BFGS-B', bounds=[(.6,1.6),(-.4,.4),(-.4,.4)])
    if not fit.success: raise RuntimeError(fit.message)
    candidates = [('poisson', [1.,0.,0.]), ('poisson-calibre', fit.x.tolist())]
    selected = min(candidates, key=lambda x: baseline.logloss(baseline.calibrate(raw[valid], x[1]), y[valid]))
    return rho, raw, selected, candidates


def run(cache):
    df, provenance, _ = baseline.load_history(cache)
    y = df.outcome.to_numpy(dtype=int)
    train = (df.Date < baseline.TRAIN_END).to_numpy()
    valid = ((df.Date >= baseline.TRAIN_END) & (df.Date < baseline.VALID_END)).to_numpy()
    test = (df.Date >= baseline.VALID_END).to_numpy()
    lambdas = baseline.rolling_goals(df)
    rho, raw, selected, candidates = fit_model(lambdas, y, train, valid)
    p = baseline.calibrate(raw, selected[1])
    market = baseline.power_probabilities(df[['home_open','draw_open','away_open']].to_numpy())
    def period(mask):
        d = df[mask]
        return dict(start=d.Date.min().strftime('%Y-%m-%d'), end=d.Date.max().strftime('%Y-%m-%d'), matches=len(d))
    def reliability(q, outcomes):
        vals=q.max(axis=1); wins=(q.argmax(axis=1)==outcomes)
        return [dict(lower=lo, upper=lo+.1, n=int(((vals>=lo)&(vals<lo+.1)).sum()), predicted=float(vals[(vals>=lo)&(vals<lo+.1)].mean()), observed=float(wins[(vals>=lo)&(vals<lo+.1)].mean())) for lo in [.3,.4,.5,.6,.7,.8,.9] if ((vals>=lo)&(vals<lo+.1)).any()]
    td = df[test].reset_index(drop=True)
    return dict(schemaVersion=1, modelId=VERSION, mode='paper', realMoneyEnabled=False, productionEnabled=False,
        sportingInputs=['scores finaux des journées antérieures','forces domicile/extérieur','décroissance temporelle','moyennes du championnat'], oddsAreModelInputs=False,
        dataRevision=baseline.REVISION, sourceFiles=provenance, parameters=dict(rho=rho, theta=selected[1], selected=selected[0]),
        periods={k:period(v) for k,v in [('train',train),('validation',valid),('test',test)]},
        selection=[dict(name=n, theta=t, validation=baseline.metrics(baseline.calibrate(raw[valid],t),y[valid])) for n,t in candidates],
        test=dict(sports=baseline.metrics(p[test],y[test]), market=baseline.metrics(market[test],y[test]), calibration=reliability(p[test],y[test])),
        rules={m:rules(td,p[test],m) for m in ['safe','algo']},
        rollingTests=[dict(year=int(year), sports=baseline.metrics(p[test][(td.Date.dt.year==year).to_numpy()],td[td.Date.dt.year==year].outcome.to_numpy(dtype=int))) for year in sorted(td.Date.dt.year.unique())],
        limitations=['Période finale déjà explorée dans une étude antérieure : résultats exploratoires, pas un nouveau test vierge.', 'Rendements historiques aux moyennes d’ouverture, pas aux prix Winamax exécutables.', 'Aucune cote ne sert à apprendre les probabilités sportives ; les prix servent uniquement à évaluer les paris.', 'Paramètres figés après validation ; forces actualisées seulement après toutes les prédictions de la journée.', 'Pas de transfert des forces de 2024 vers 2026 : les pronostics actuels exigent des scores récents de l’application.', 'L’indépendance des deux matchs du combiné reste une hypothèse.'])

if __name__ == '__main__':
    a=argparse.ArgumentParser();a.add_argument('--cache',type=Path,default=Path('/tmp/combi-history'));a.add_argument('--output',type=Path,default=Path('data/sports-model-report.json'));args=a.parse_args();args.cache.mkdir(parents=True,exist_ok=True)
    report=run(args.cache);args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:report[k] for k in ['parameters','test','rules']},ensure_ascii=False,indent=2))
