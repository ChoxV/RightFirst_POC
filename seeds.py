"""How much do the headline figures move with a different random draw of crashes? (README section 6)"""
import numpy as np
from build_data import build
from evaluate import make_cases, simulate, summarise

nodes, edges, hos, corridors, names = build()
bases = [names.index(t) for t in ("MGM area", "Jangaon", "Narsampet", "Parkal", "Mulugu", "Wardhannapet")]
rows = []
for s in range(20):
    r = simulate(make_cases(corridors, seed=s), nodes, edges, hos, bases, seed=s + 100)
    rows.append(summarise(r[r.need.isin(["head", "torso"])]).within_60_pct)
a = np.array(rows)
for name, lo, mean, hi in zip(rows[0].index, a.min(0), a.mean(0), a.max(0)):
    print(f"{name:24s} min {lo:.1f}  mean {mean:.1f}  max {hi:.1f}")
