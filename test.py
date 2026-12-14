"""python test.py : hand-checked cases."""
import numpy as np
import pandas as pd
from core import CFG, Network, choose, outcome, standby

# line road, 60 km/h so km == minutes: scene(0) - A(5) - B(25)
nodes = pd.DataFrame({"id": [0, 1, 2], "x": [0, 5, 25], "y": [0, 0, 0]})
net = Network(nodes, pd.DataFrame({"a": [0, 1], "b": [1, 2], "speed_kmh": [60, 60]}))
th = net.times_from([1, 2])
t, between, listed = th[:, 0], th[:, [1, 2]], np.array([False, True])
assert np.allclose(t, [5, 25])
assert choose(t, between, listed, "head")[:2] == (1, 1)
assert outcome(t, between, 0, listed) == (5 + CFG["referral"] + 20, True)
assert outcome(t, between, 1, listed) == (25.0, False)
# unstable and the capable hospital is only 20 min further: still go direct
assert choose(t, between, listed, "head", unstable=True)[:2] == (1, 1)
# further than the detour limit: stabilise first, then move
assert choose(t, between, listed, "head", True, dict(CFG, detour_limit=10)) == (0, 1, 5 + CFG["stabilise"] + 20)
try:
    choose(t, between, np.array([False, False]), "head")
    raise AssertionError("should escalate")
except ValueError:
    pass
chosen, _ = standby(np.array([[1.0, 90], [90, 1.0], [40, 40]]), np.array([20.0, 20]), np.ones(2), 2)
assert sorted(chosen) == [0, 1]
print("all checks passed")

# Warangal data
from build_data import H, LOCALITIES, build, check_distances
assert all(abs(model - real) <= 3 for model, real in check_distances().values()), check_distances()
hos = build()[2]
assert hos.name.iloc[0] == "MGM Hospital" and H.name.is_unique
assert set(hos.area[hos.neuro == 1]) <= set(LOCALITIES)   # neurosurgery only inside the tri-city
assert (hos[hos.basis == "name only"][["surgery", "ortho", "neuro", "poly"]] == 0).all().all()
print("data checks passed")
