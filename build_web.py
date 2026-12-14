"""Writes web/rightfirst.html: one offline page for call takers and bystanders (English, Telugu, Hindi)."""
import json
from build_data import LOCALITIES, TOWNS, build
from core import CFG, NEEDS
from evaluate import MODE_SPEED, PERIODS, PICKUP, network

nodes, edges, hos, corridor_nodes, names = build()
bases = [names.index(t) for t in ("MGM area", "Jangaon", "Narsampet", "Parkal", "Mulugu", "Wardhannapet")]
th = {p: network(nodes, edges, p).times_from(hos.node).round(2).tolist() for p in PERIODS}
tb = {p: network(nodes, edges, p).times_from(bases).min(axis=0).round(2).tolist() for p in PERIODS}
data = dict(nodes=nodes[["x", "y"]].values.tolist(), edges=edges[["a", "b"]].values.tolist(), towns=names,
            latlon=[list(TOWNS[n][:2]) for n in names], hospitals=json.loads(hos.to_json(orient="records")),
            th=th, tb=tb, needs=NEEDS, cfg=CFG, speed=MODE_SPEED, pickup=PICKUP, areas=len(LOCALITIES))
open("web/rightfirst.html", "w", encoding="utf-8").write(
    open("template.html", encoding="utf-8").read().replace("/*DATA*/", json.dumps(data)))
print("wrote web/rightfirst.html")
