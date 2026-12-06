"""Modèle contextuel sans prix : même moteur en étude et en suivi prospectif."""
import math
from sports_probability import SportsState, probabilities, name

VERSION = 'sports-context-v2'
FEATURES = ['intercept', 'elo_difference', 'opponent_adjusted_form', 'recent_goal_difference',
            'venue_goal_difference', 'domestic_rest_difference']


class ContextState(SportsState):
    def __init__(self):
        super().__init__()
        self.elo, self.results = {}, {}

    def features(self, league, home, away, day):
        keys = [(league, name(t)) for t in (home, away)]
        rows = [self.results.get(k, []) for k in keys]
        recent = [r[-5:] for r in rows]
        venue = [[r for r in rows[i] if r['side'] == s][-5:] for i, s in enumerate(['home', 'away'])]
        def avg(rs, field):
            return sum(r[field] for r in rs) / len(rs) if rs else 0.
        rests = [min(21, max(0, day-r[-1]['day'])) if r else 7 for r in rows]
        return [1., (self.elo.get(keys[0], 1500)-self.elo.get(keys[1], 1500))/400,
                avg(recent[0], 'residual')-avg(recent[1], 'residual'),
                (avg(recent[0], 'gd')-avg(recent[1], 'gd'))/6,
                (avg(venue[0], 'gd')-avg(venue[1], 'gd'))/6,
                (math.log1p(rests[0])-math.log1p(rests[1]))/2]

    def update(self, league, home, away, day, hg, ag):
        keys = [(league, name(t)) for t in (home, away)]
        expected = 1/(1+10**((self.elo.get(keys[1], 1500)-self.elo.get(keys[0], 1500)-100)/400))
        actual = 1. if hg > ag else .5 if hg == ag else 0.
        for i, side in enumerate(['home', 'away']):
            self.elo[keys[i]] = self.elo.get(keys[i], 1500)+20*(actual-expected)*(1 if i == 0 else -1)
            self.results.setdefault(keys[i], []).append(dict(day=day, side=side,
                gd=max(-3, min(3, (hg-ag)*(1 if i == 0 else -1))),
                residual=(actual-expected)*(1 if i == 0 else -1), loss=(actual == 0 if i == 0 else actual == 1)))
        super().update(league, home, away, day, hg, ag)

    def sporting_gate(self, league, home, away, day, side):
        reasons = list(self.coverage(league, home, away, day)['reasons'])
        for t, venue in [(home, 'home'), (away, 'away')]:
            rows = self.results.get((league, name(t)), [])
            if len([r for r in rows if r['side'] == venue]) < 3:
                reasons.append(t+' : moins de trois résultats dans ce rôle domicile/extérieur')
        selected = self.results.get((league, name(home if side == 0 else away)), [])[-5:]
        if sum(r['loss'] for r in selected) >= 3:
            reasons.append('Équipe soutenue : au moins trois défaites dans les cinq derniers matchs de championnat')
        return reasons


def predict(state, league, home, away, day, report):
    params = report['baseParameters']
    p = probabilities(state.lambdas(league, home, away, day), params['rho'], params['theta'])
    x = state.features(league, home, away, day)
    if report['selected'] == 'contextual':
        w = report['coefficients']
        logits = [math.log(p[i])+sum(a*b for a, b in zip(x, w[i])) if i < 2 else math.log(p[i]) for i in range(3)]
        q = [math.exp(v-max(logits)) for v in logits]
        p = [v/sum(q) for v in q]
    return p, x
