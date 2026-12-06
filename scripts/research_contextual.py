#!/usr/bin/env python3
"""Validation chronologique d'un résidu contextuel ; aucune optimisation sur le test."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
import research_model as base
import research_sports as old
from contextual_probability import ContextState, FEATURES, VERSION
from sports_probability import probabilities


def ticket_results(df, p, gates, method):
    # Même sélecteur et mêmes seuils que les nouveaux tickets. Le contexte web n'est
    # pas simulé : seuls les filtres calculables sur les scores sont évalués ici.
    from contextual_paper import choose
    tickets=[]
    for day, part in df.groupby(df.Date.dt.strftime('%Y-%m-%d'), sort=True):
        observations=[]
        for i,r in part.iterrows():
            observations.append(dict(matchId=str(i),sport='football',league=r.leagueCode,home=r.HomeTeam,away=r.AwayTeam,kickoff=day+'T12:00Z',date=day,asOf=day+'T00:00Z',
                prices=[float(r.home_open),float(r.draw_open),float(r.away_open)],probabilities=p[i].tolist(),marketProbabilities=[None]*3,features=None,
                gates={str(s):[] if gates[i,j] else ['Couverture ou forme insuffisante'] for j,s in enumerate([0,2])},
                context=dict(id='historical-score-only',generatedAt=day+'T00:00Z')))
        t=choose(observations,method)
        if t:
            won=all(int(df.loc[int(l['matchId']),'outcome'])==(0 if l['code']=='1' else 2) for l in t['legs'])
            tickets.append(dict(date=day,odds=t['odds'],probability=t['probability'],won=won,net=t['odds']-1 if won else -1))
    s=base.summarise(tickets);s.update(drawdownUnits=old.drawdown(tickets),profitableEvidence=False);return s


def matrix(df, params):
    state = ContextState(); x = np.empty((len(df), len(FEATURES))); p = np.empty((len(df), 3)); gates = []
    for date, part in df.groupby('Date', sort=True):
        day = date.toordinal()
        for r in part.itertuples():
            x[r.Index] = state.features(r.leagueCode, r.HomeTeam, r.AwayTeam, day)
            p[r.Index] = probabilities(state.lambdas(r.leagueCode, r.HomeTeam, r.AwayTeam, day), params['rho'], params['theta'])
            gates.append((r.Index, [not state.sporting_gate(r.leagueCode, r.HomeTeam, r.AwayTeam, day, s) for s in [0, 2]]))
        for r in part.itertuples():
            state.update(r.leagueCode, r.HomeTeam, r.AwayTeam, day, r.FTHG, r.FTAG)
    gate = np.zeros((len(df), 2), dtype=bool)
    for i, g in gates: gate[i] = g
    return x, p, gate


def apply(p, x, weights):
    logits = np.log(p).copy(); logits[:, :2] += x @ np.asarray(weights).T
    logits -= logits.max(axis=1)[:, None]; q = np.exp(logits)
    return q/q.sum(axis=1)[:, None]


def fit(x, p, y, train, valid):
    candidates = [dict(name='base', regularization=None, coefficients=np.zeros((2, x.shape[1])).tolist(), validation=base.metrics(p[valid], y[valid]))]
    xt, pt, yt = x[train], p[train], y[train]
    onehot = np.eye(3)[yt]
    for ridge in [10., 100., 1000.]:
        def objective(flat):
            w = flat.reshape(2, x.shape[1]); q = apply(pt, xt, w)
            loss = -np.log(np.clip(q[np.arange(len(yt)), yt], 1e-12, 1)).sum()+ridge*(w*w).sum()/2
            grad = ((q-onehot)[:, :2].T @ xt)+ridge*w
            return loss, grad.ravel()
        result = minimize(objective, np.zeros(2*x.shape[1]), jac=True, method='L-BFGS-B', options={'maxiter':250, 'ftol':1e-11})
        if not result.success: raise RuntimeError(result.message)
        w = result.x.reshape(2, x.shape[1]).tolist()
        candidates.append(dict(name='contextual', regularization=ridge, coefficients=w,
                               validation=base.metrics(apply(p[valid], x[valid], w), y[valid])))
    # Le test, les cotes et le rendement ne peuvent pas choisir les coefficients.
    selected = min(candidates, key=lambda c:c['validation']['logLoss'])
    return selected, candidates


def run(cache, root):
    df, provenance, _ = base.load_history(cache); params = json.loads((root/'data/sports-model-report.json').read_text())['parameters']
    x, p, gates = matrix(df, params); y = df.outcome.to_numpy(dtype=int)
    train = (df.Date < base.TRAIN_END).to_numpy(); valid = ((df.Date >= base.TRAIN_END)&(df.Date < base.VALID_END)).to_numpy(); test = (df.Date >= base.VALID_END).to_numpy()
    selected, candidates = fit(x, p, y, train, valid); q = apply(p, x, selected['coefficients'])
    market = base.power_probabilities(df[['home_open','draw_open','away_open']].to_numpy())
    td = df[test].reset_index(drop=True)
    def period(mask):
        d = df[mask]; return dict(start=str(d.Date.min().date()), end=str(d.Date.max().date()), matches=len(d))
    return dict(schemaVersion=1, modelId=VERSION, mode='paper', realMoneyEnabled=False, productionEnabled=False,
        oddsAreModelInputs=False, features=FEATURES, baseParameters=params, selected=selected['name'],
        regularization=selected['regularization'], coefficients=selected['coefficients'], selection=candidates,
        periods={k:period(v) for k,v in [('train',train),('validation',valid),('test',test)]}, sourceFiles=provenance,
        test=dict(contextual=base.metrics(q[test],y[test]), baseline=base.metrics(p[test],y[test]), market=base.metrics(market[test],y[test])),
        rules={k:ticket_results(td,q[test],gates[test],k) for k in ['tres_sur','safe','algo']},
        baselineRules={k:old.rules(td,p[test],k) for k in ['safe','algo']},
        fullContextBacktested=False, confirmatory=False,
        limitations=['Période de test déjà explorée : comparaison exploratoire uniquement.',
            'Cotes moyennes d’ouverture historiques : pas des prix Winamax exécutés.',
            'Absences horodatées et repos toutes compétitions indisponibles historiquement : les rendements testent le noyau sportif et les filtres de forme, pas le système complet.',
            'Les effets des absences ne sont pas chiffrés : une alerte ou une vérification manquante bloque le nouveau ticket.',
            'Repos du modèle calculé dans le championnat ; le filtre prospectif ajoute le repos toutes compétitions connu.',
            'Équipes, compétitions, xG ou compositions non couvertes ne reçoivent aucune donnée inventée.'])


if __name__ == '__main__':
    a=argparse.ArgumentParser();a.add_argument('--cache',type=Path,default=Path('/tmp/combi-history'));a.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);args=a.parse_args()
    report=run(args.cache,args.root);(args.root/'data/contextual-model-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['selected','regularization','test','rules','baselineRules']},indent=2))
