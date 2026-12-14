"""RightFirst: choose the hospital that gives the shortest time to DEFINITIVE care."""
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

CAPS = ["surgery", "ortho", "neuro", "poly"]
# What each bystander-reported picture needs. Screening assumptions: a clinician must approve them.
NEEDS = {"head": ["neuro"], "torso": ["surgery", "poly"], "limb": ["ortho"], "minor": []}
# All times in minutes. Assumed values; replace with local measurements.
CFG = dict(dispatch=3.0, on_scene=10.0, referral=45.0, stabilise=20.0, detour_limit=20.0, golden=60.0)


class Network:
    def __init__(self, nodes, edges):
        """nodes: id,x,y (km). edges: a,b,speed_kmh. Node ids are 0..n-1."""
        self.nodes = nodes
        a, b = edges.a.to_numpy(), edges.b.to_numpy()
        length = np.hypot(nodes.x.to_numpy()[a] - nodes.x.to_numpy()[b],
                          nodes.y.to_numpy()[a] - nodes.y.to_numpy()[b])
        minutes = length / edges.speed_kmh.to_numpy() * 60
        n = len(nodes)
        self.graph = csr_matrix((np.r_[minutes, minutes], (np.r_[a, b], np.r_[b, a])), shape=(n, n))

    def times_from(self, sources):
        return dijkstra(self.graph, indices=list(sources))


def capable(hospitals, need):
    ok = np.ones(len(hospitals), bool)
    for c in NEEDS[need]:
        ok &= hospitals[c].to_numpy(bool)
    return ok


def choose(t_scene, t_between, listed, need, unstable=False, cfg=CFG):
    """Pick the first hospital. t_scene: scene->hospital minutes; listed: believed capable.
    Returns (first_hospital, final_hospital, expected_minutes_from_leaving_scene)."""
    cap = np.flatnonzero(listed)
    if len(cap) == 0:
        raise ValueError(f"no hospital lists the capability for '{need}': escalate to the control room")
    near = int(np.argmin(t_scene))
    best = int(cap[np.argmin(t_scene[cap])])
    # Airway or uncontrolled bleeding: do not drive far past help.
    if unstable and not listed[near] and t_scene[best] - t_scene[near] > cfg["detour_limit"]:
        onward = int(cap[np.argmin(t_between[near, cap])])
        return near, onward, t_scene[near] + cfg["stabilise"] + t_between[near, onward]
    return best, best, float(t_scene[best])


def outcome(t_scene, t_between, first, actual, cfg=CFG, stabilised=False):
    """What really happens after driving to `first`. actual: truly capable right now.
    Returns (minutes from leaving scene to definitive care, transferred?)."""
    if actual[first]:
        return float(t_scene[first]), False
    cap = np.flatnonzero(actual)
    if len(cap) == 0:
        return float("inf"), True
    nxt = int(cap[np.argmin(t_between[first, cap])])
    wait = cfg["stabilise"] if stabilised else cfg["referral"]
    return float(t_scene[first] + wait + t_between[first, nxt]), True


def standby(t_candidate, scene_to_care, weights, k, cfg=CFG):
    """Greedy maximal covering: pick k ambulance standby points.
    t_candidate[c, s] = minutes from candidate c to crash site s."""
    fixed = cfg["dispatch"] + cfg["on_scene"]
    covered = lambda t: weights[(fixed + t + scene_to_care) <= cfg["golden"]].sum()
    chosen, best_t = [], np.full(t_candidate.shape[1], np.inf)
    for _ in range(k):
        rest = [c for c in range(len(t_candidate)) if c not in chosen]
        # most newly covered crashes first, then lowest weighted response time
        key = lambda c: (covered(np.minimum(best_t, t_candidate[c])),
                         -(weights * np.minimum(np.minimum(best_t, t_candidate[c]), 999)).sum())
        c = max(rest, key=key)
        chosen.append(c)
        best_t = np.minimum(best_t, t_candidate[c])
    return chosen, best_t


def load(folder):
    r = lambda n: pd.read_csv(f"{folder}/{n}.csv")
    return Network(r("nodes"), r("edges")), r("hospitals"), r("bases"), r("sites")
