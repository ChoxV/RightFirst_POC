"""Replay synthetic crashes on Warangal-area corridors under Indian travel conditions."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from build_data import CITY_CRASH_WEIGHT, CITY_DETOUR, CORRIDORS, DETOUR, LOCALITIES, build
from core import CFG, Network, capable, choose, outcome, standby

# All ASSUMED. Ambulance speed in km/h: (city, within 8 km of Warangal centre; rural highway)
PERIODS = {"day": (25, 45), "evening peak": (18, 38), "night": (35, 45)}
PERIOD_SHARE = {"day": .45, "evening peak": .30, "night": .25}
ON_DUTY = {"day": .90, "evening peak": .85, "night": .70}      # specialist cover present
# How victims travel, rescaled to 100%: 108 share (31%) from a Central India study (PMC13722254);
# auto (32%) and private vehicle (25%) from a Haryana study cited in it. Neither is from Warangal.
MODE_SHARE = {"108 ambulance": .36, "auto-rickshaw": .36, "private vehicle": .28}
MODE_SPEED = {"108 ambulance": 1.0, "auto-rickshaw": .65, "private vehicle": .9}
PICKUP = {"auto-rickshaw": 8.0, "private vehicle": 8.0}        # minutes to find a vehicle and load
NEED_SHARE = {"head": .35, "torso": .15, "limb": .35, "minor": .15}
UNSTABLE = .10
POLICIES = ["Nearest facility", "Serious cases to MGM", "RightFirst, list only", "RightFirst, live status"]


def network(nodes, edges, period, factor=1.0):
    city, rural = PERIODS[period]
    mid = (nodes[["x", "y"]].to_numpy()[edges.a] + nodes[["x", "y"]].to_numpy()[edges.b]) / 2
    street = (edges.corridor == "city").to_numpy()
    speed = np.where(street | (np.linalg.norm(mid, axis=1) < 8), city, rural) * factor / np.where(street, CITY_DETOUR, DETOUR)
    return Network(nodes, edges.assign(speed_kmh=speed))


def make_cases(corridor_nodes, n=4000, seed=5):
    rng = np.random.default_rng(seed)
    pick = lambda d: rng.choice(list(d), n, p=np.array(list(d.values())) / sum(d.values()))
    corr = pick({**{c[0]: c[3] for c in CORRIDORS}, "Inside the tri-city": CITY_CRASH_WEIGHT})
    cases = pd.DataFrame({"corridor": corr, "node": [int(rng.choice(corridor_nodes[c])) for c in corr],
                          "period": pick(PERIOD_SHARE), "mode": pick(MODE_SHARE), "need": pick(NEED_SHARE),
                          "unstable": rng.random(n) < UNSTABLE})
    cases.loc[cases.need.isin(["limb", "minor"]), "unstable"] = False
    return cases


def simulate(cases, nodes, edges, hos, base_nodes, cfg=CFG, duty_shift=0.0, speed_factor=1.0, bystander_use=1.0, seed=1, claims=True):
    if not claims:  # use only what a government list states
        hos = hos[hos.basis != "hospital's own claim"].reset_index(drop=True)
    rng = np.random.default_rng(seed)
    hn = hos.node.to_numpy()
    nets = {p: network(nodes, edges, p, speed_factor) for p in PERIODS}
    th = {p: net.times_from(hn) for p, net in nets.items()}
    tb = {p: net.times_from(base_nodes).min(axis=0) for p, net in nets.items()}
    mgm = 0
    rows = []
    for k, s in enumerate(cases.itertuples()):
        slow = 1 / MODE_SPEED[s.mode]
        t = th[s.period][:, s.node] * slow
        between = th[s.period][:, hn] * slow
        listed = capable(hos, s.need)
        duty = rng.random(len(hos)) < np.clip(ON_DUTY[s.period] + duty_shift, 0, 1)
        actual = listed & (duty if s.need != "minor" else True)
        if not actual.any():
            actual = listed                                  # on-call specialist is summoned
        before = (cfg["dispatch"] + tb[s.period][s.node] + cfg["on_scene"]) if s.mode == "108 ambulance" else PICKUP[s.mode]
        near = int(rng.choice(np.flatnonzero(t <= t.min() + 1e-9)))  # any hospital in the closest area
        uses = rng.random() < bystander_use or s.mode == "108 ambulance"
        for p in POLICIES:
            if p.startswith("RightFirst") and uses:
                known = listed if p.endswith("list only") else actual
                first, final, _ = choose(t, between, known, s.need, bool(s.unstable), cfg)
                stab = first != final
            else:
                first = mgm if (p == "Serious cases to MGM" and s.need in ("head", "torso")) else near
                stab = bool(s.unstable)
            mins, moved = outcome(t, between, first, actual, cfg, stab)
            rows.append((k, p, s.corridor, s.period, s.mode, s.need, before + mins, moved))
    return pd.DataFrame(rows, columns="case policy corridor period mode need minutes transferred".split())


def summarise(res):
    g = res.groupby("policy", sort=False)
    return pd.DataFrame({"within_60_pct": g.minutes.apply(lambda m: 100 * (m <= CFG["golden"]).mean()),
                         "median_min": g.minutes.median(), "p90_min": g.minutes.quantile(.9),
                         "transferred_pct": 100 * g.transferred.mean()}).loc[POLICIES].round(1)


def main():
    nodes, edges, hos, corridor_nodes, names = build()
    bases = [names.index(t) for t in ("MGM area", "Jangaon", "Narsampet", "Parkal", "Mulugu", "Wardhannapet")]  # ASSUMED
    cases = make_cases(corridor_nodes)
    res = simulate(cases, nodes, edges, hos, bases)
    serious = res[res.need.isin(["head", "torso"])]
    summarise(res).to_csv("out/all_cases.csv")
    summarise(serious).to_csv("out/serious.csv")
    for col in ("need", "mode", "period"):
        pd.concat({v: summarise(g) for v, g in res.groupby(col)}, names=[col, "policy"]).to_csv(f"out/by_{col}.csv")

    sens = []
    for label, kw in [("base", {}), ("referral 20 min", dict(cfg=dict(CFG, referral=20))),
                      ("referral 90 min", dict(cfg=dict(CFG, referral=90))), ("monsoon: speeds -20%", dict(speed_factor=.8)),
                      ("speeds +20%", dict(speed_factor=1.2)), ("specialist cover -20 points", dict(duty_shift=-.2)),
                      ("half of bystanders use it", dict(bystander_use=.5)), ("no bystander uses it", dict(bystander_use=0.0)),
                      ("government list only, no hospital claims", dict(claims=False))]:
        r = simulate(cases, nodes, edges, hos, bases, **kw)
        t = summarise(r[r.need.isin(["head", "torso"])])
        sens.append(dict(scenario=label, **{p: t.loc[p, "within_60_pct"] for p in POLICIES}))
    sens = pd.DataFrame(sens)
    sens.to_csv("out/sensitivity.csv", index=False)

    # Golden-hour gap: best case for a head injury, by ambulance, in the day, any listed neurosurgery centre.
    net = network(nodes, edges, "day")
    neuro = hos.node[hos.neuro == 1].to_numpy()
    to_care = net.times_from(neuro).min(axis=0)
    resp = net.times_from(bases).min(axis=0)
    reach = CFG["dispatch"] + resp + CFG["on_scene"] + to_care <= CFG["golden"]
    gap = pd.DataFrame([(c, round(100 * float(reach[p].mean()))) for c, p in corridor_nodes.items()],
                       columns=["corridor", "length_with_neuro_reachable_in_60_pct"])
    gap.to_csv("out/golden_hour_gap.csv", index=False)

    # Ambulance standby points: plan on half the cases, test on the other half.
    cand = np.arange(0, len(nodes), 3)
    tc = net.times_from(cand)[:, cases.node]
    live = res[(res.policy == POLICIES[-1])].sort_values("case")
    amb = (live["mode"] == "108 ambulance").to_numpy()
    now = net.times_from(bases).min(axis=0)[cases.node]
    care = np.where(amb, live.minutes.to_numpy() - CFG["dispatch"] - CFG["on_scene"], np.nan)
    care = care - np.array([network(nodes, edges, p).times_from(bases).min(axis=0)[n] for p, n in zip(cases.period, cases.node)])
    idx = np.flatnonzero(amb)
    np.random.default_rng(3).shuffle(idx)
    train, test = idx[::2], idx[1::2]
    chosen, _ = standby(tc[:, train], care[train], np.ones(len(train)), len(bases))
    planned = tc[chosen].min(axis=0)
    cover = lambda t: round(100 * float((CFG["dispatch"] + CFG["on_scene"] + t[test] + care[test] <= CFG["golden"]).mean()), 1)
    plan = dict(ambulances=len(bases), tested_on_unseen_calls=int(len(test)),
                current_within_60_pct=cover(now), planned_within_60_pct=cover(planned),
                current_median_response_min=round(float(np.median(now[test])), 1),
                planned_median_response_min=round(float(np.median(planned[test])), 1))
    json.dump(plan, open("out/standby.json", "w"), indent=2)

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.barh(gap.corridor, gap.length_with_neuro_reachable_in_60_pct, color="#1d6f66")
    ax.set(xlim=(0, 100), xlabel="% of corridor length from which neurosurgery is reachable within 60 min (modelled)")
    fig.tight_layout()
    fig.savefig("out/golden_hour_gap.png", dpi=150)

    print("ALL\n", summarise(res), "\nSERIOUS\n", summarise(serious))
    for need in ("head", "torso", "limb"):
        print(need, "\n", summarise(res[res.need == need]))
    print(sens.to_string(index=False), "\n", gap.to_string(index=False), "\n", plan)


if __name__ == "__main__":
    main()
