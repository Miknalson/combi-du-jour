"""Probabilités sportives : scores passés uniquement, aucun prix bookmaker en entrée."""
import math
import unicodedata
from datetime import date

VERSION = 'sports-goals-v1'
LEAGUES = ('PL', 'L1', 'BL', 'SA', 'LIGA')

def name(value):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD', value.lower()) if not unicodedata.combining(c)).split())

class SportsState:
    def __init__(self):
        self.teams, self.leagues, self.counts, self.last = {}, {}, {}, {}

    @staticmethod
    def decayed(state, day, half):
        if state is None:
            return [0., 0., 0., day]
        factor = 2 ** (-(day - state[3]) / half)
        return [v * factor for v in state[:3]] + [day]

    def lambdas(self, league, home, away, day):
        league_state = self.decayed(self.leagues.get(league), day, 365)
        hm = (league_state[1] + 150) / (league_state[0] + 100)
        am = (league_state[2] + 120) / (league_state[0] + 100)
        h = self.decayed(self.teams.get((league, name(home), 'home')), day, 180)
        a = self.decayed(self.teams.get((league, name(away), 'away')), day, 180)
        lh = hm * ((h[1] + 10*hm)/(h[0]+10)/hm) * ((a[2]+10*hm)/(a[0]+10)/hm)
        la = am * ((a[1] + 10*am)/(a[0]+10)/am) * ((h[2]+10*am)/(h[0]+10)/am)
        return [max(.2, min(4.5, lh)), max(.2, min(4.5, la))]

    def update(self, league, home, away, day, hg, ag):
        for team, side, scored, conceded in [(home, 'home', hg, ag), (away, 'away', ag, hg)]:
            key = (league, name(team), side)
            s = self.decayed(self.teams.get(key), day, 180)
            self.teams[key] = [s[0]+1, s[1]+scored, s[2]+conceded, day]
            k = (league, name(team))
            self.counts[k] = self.counts.get(k, 0) + 1
            self.last[k] = day
        s = self.decayed(self.leagues.get(league), day, 365)
        self.leagues[league] = [s[0]+1, s[1]+hg, s[2]+ag, day]

    def coverage(self, league, home, away, day):
        counts = [self.counts.get((league, name(t)), 0) for t in (home, away)]
        ages = [day-self.last.get((league, name(t)), -100000) for t in (home, away)]
        reasons = []
        if league not in LEAGUES:
            reasons.append('Championnat hors étude')
        if min(counts) < 6:
            reasons.append('Moins de 6 résultats sportifs antérieurs par équipe')
        if max(ages) > 60:
            reasons.append('Résultats sportifs absents ou vieux de plus de 60 jours')
        if self.leagues.get(league, [0])[0] < 30:
            reasons.append('Moins de 30 résultats antérieurs dans ce championnat')
        return {'teamMatches': counts, 'ageDays': ages, 'reasons': reasons}


def probabilities(lambdas, rho, theta):
    lh, la = lambdas
    h = [math.exp(-lh)*lh**i/math.factorial(i) for i in range(13)]
    a = [math.exp(-la)*la**i/math.factorial(i) for i in range(13)]
    p = [0., 0., 0.]
    for i in range(13):
        for j in range(13):
            correction = {(0,0): 1-lh*la*rho, (0,1): 1+lh*rho, (1,0): 1+la*rho, (1,1): 1-rho}.get((i,j), 1)
            p[0 if i > j else 1 if i == j else 2] += h[i]*a[j]*correction
    if min(p) <= 0:
        raise ValueError('Probabilités invalides')
    t, home, draw = theta
    logits = [math.log(x/sum(p))/t+b for x,b in zip(p, [home, draw, 0])]
    q = [math.exp(x-max(logits)) for x in logits]
    return [x/sum(q) for x in q]
