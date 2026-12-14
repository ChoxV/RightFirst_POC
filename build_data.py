"""Warangal-Hanamkonda-Kazipet inputs. Each file says what is sourced and what is ASSUMED."""
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

LAT0, LON0 = 18.0, 79.5833
km = lambda lat, lon: ((lon - LON0) * 111.32 * np.cos(np.radians(LAT0)), (lat - LAT0) * 110.57)

# name: (lat, lon, source). City areas first, then towns. Points are area centres, not hospital gates.
TOWNS = {
 "Warangal": (17.9689, 79.5941, "Wikipedia"), "MGM area": (17.9899, 79.5932, "latlong.net"),
 "Hanamkonda": (18.0040, 79.5610, "latlong.net, area centre"), "Naimnagar": (18.0160, 79.5570, "ASSUMED"),
 "Hunter Road": (17.9900, 79.5700, "ASSUMED"), "Mulugu Road": (18.0080, 79.6000, "ASSUMED"),
 "Arepally": (18.0290, 79.6201, "latlong.net"), "Fathimanagar": (17.9775, 79.5351, "latlong.net, Darga Chowrastha"),
 "Kazipet": (17.9724, 79.5034, "latlong.net"),
 "Station Ghanpur": (17.8618, 79.3772, "findlatitudeandlongitude.com"), "Jangaon": (17.7227, 79.1518, "Wikipedia"),
 "Wardhannapet": (17.7736, 79.5750, "Wikipedia"), "Narsampet": (17.9264, 79.8969, "Wikipedia"),
 "Mulugu": (18.1911, 79.9431, "Wikipedia"), "Parkal": (18.2000, 79.7167, "Wikidata"),
 "Huzurabad": (18.2018, 79.3966, "Apple Maps"),
}
LOCALITIES = list(TOWNS)[:9]
CITY_ROADS = [("Kazipet", "Fathimanagar"), ("Fathimanagar", "Hanamkonda"), ("Fathimanagar", "Hunter Road"),
              ("Hanamkonda", "Naimnagar"), ("Hanamkonda", "Hunter Road"), ("Hanamkonda", "MGM area"),
              ("Hunter Road", "MGM area"), ("Hunter Road", "Warangal"), ("MGM area", "Warangal"),
              ("MGM area", "Mulugu Road"), ("Mulugu Road", "Arepally")]
# corridor, from, to, weight for where crashes fall, how the weight was set
CORRIDORS = [
 ("Khammam road to Wardhannapet", "Warangal", "Wardhannapet", 108, "police count, 3 years, whole stretch"),
 ("Karimnagar road to Huzurabad", "Naimnagar", "Huzurabad", 79, "police count, 3 years, whole stretch"),
 ("Kazipet-Ghanpur (NH-163)", "Kazipet", "Station Ghanpur", 40, "ASSUMED"),
 ("Ghanpur-Jangaon (NH-163)", "Station Ghanpur", "Jangaon", 50, "ASSUMED"),
 ("Arepally-Mulugu", "Arepally", "Mulugu", 75, "ASSUMED"),
 ("Warangal-Narsampet", "Warangal", "Narsampet", 60, "ASSUMED"),
 ("Arepally-Parkal", "Arepally", "Parkal", 45, "ASSUMED"),
 ("Parkal-Mulugu", "Parkal", "Mulugu", 20, "ASSUMED"),
 ("Narsampet-Mulugu", "Narsampet", "Mulugu", 20, "ASSUMED"),
]
CITY_CRASH_WEIGHT = 120   # ASSUMED share for crashes inside the tri-city
DETOUR = 1.06             # highway length / straight line; checked against published distances
CITY_DETOUR = 1.15        # city street length / straight line, set so road km match published ones within 3 km
ROAD_KM = {"Jangaon": 59, "Narsampet": 36, "Wardhannapet": 26}  # published driving distances from Warangal
STEPS = 25
H = pd.read_csv(__file__.replace("build_data.py", "hospitals_all.csv")).fillna("")


def hospitals():
    """Hospitals used in the model, in list order (MGM first)."""
    return H[H.used == "yes"].reset_index(drop=True)


def build():
    names = list(TOWNS)
    nodes = [km(*TOWNS[n][:2]) for n in names]
    edges = [(names.index(a), names.index(b), "city") for a, b in CITY_ROADS]
    corridor_nodes = {}
    for name, a, b, w, _ in CORRIDORS:
        ia, ib = names.index(a), names.index(b)
        path = [ia]
        for k in range(1, STEPS):
            f = k / STEPS
            nodes.append(tuple((1 - f) * np.array(nodes[ia]) + f * np.array(nodes[ib])))
            path.append(len(nodes) - 1)
        path.append(ib)
        edges += [(p, q, name) for p, q in zip(path, path[1:])]
        corridor_nodes[name] = path
    corridor_nodes["Inside the tri-city"] = [names.index(n) for n in LOCALITIES]
    nodes = pd.DataFrame(nodes, columns=["x", "y"]).round(3)
    nodes.insert(0, "id", range(len(nodes)))
    edges = pd.DataFrame(edges, columns=["a", "b", "corridor"])
    hos = hospitals()
    hos["node"] = [names.index(t) for t in hos.area]
    return nodes, edges, hos, corridor_nodes, names


def check_distances():
    """Road km from Warangal in the model against published km."""
    nodes, edges, _, _, names = build()
    xy = nodes[["x", "y"]].to_numpy()
    length = np.linalg.norm(xy[edges.a] - xy[edges.b], axis=1) * np.where(edges.corridor == "city", CITY_DETOUR, DETOUR)
    graph = csr_matrix((length, (edges.a, edges.b)), shape=(len(xy), len(xy)))
    d = dijkstra(graph, directed=False, indices=names.index("Warangal"))
    return {t: (round(float(d[names.index(t)]), 1), v) for t, v in ROAD_KM.items()}


if __name__ == "__main__":
    pd.DataFrame([(n, *v) for n, v in TOWNS.items()], columns=["area", "lat", "lon", "source"]).to_csv("data/areas.csv", index=False)
    pd.DataFrame(CORRIDORS, columns=["corridor", "from", "to", "weight", "weight_basis"]).to_csv("data/corridors.csv", index=False)
    H.to_csv("data/hospitals.csv", index=False)
    print("hospitals found:", len(H), "| used:", int((H.used == "yes").sum()), "| with neurosurgery:", int(hospitals().neuro.sum()))
    print("model km vs published road km:", check_distances())
