"""Checks that the web page picks the same hospital as the Python rule on random cases. Needs playwright."""
import pathlib
import numpy as np
from playwright.sync_api import sync_playwright
from build_data import build
from core import capable, choose
from evaluate import MODE_SPEED, PERIODS, network

nodes, edges, hos, _, _ = build()
th = {p: network(nodes, edges, p).times_from(hos.node).round(2) for p in PERIODS}
MODE = {"amb": "108 ambulance", "auto": "auto-rickshaw", "car": "private vehicle"}
rng = np.random.default_rng(0)
with sync_playwright() as pw:
    page = pw.chromium.launch().new_page(viewport=dict(width=1100, height=900))
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(pathlib.Path("web/rightfirst.html").resolve().as_uri())
    for i in range(500):
        s = dict(node=int(rng.integers(len(nodes))), need=str(rng.choice(["head", "torso", "limb", "minor"])),
                 mode=str(rng.choice(list(MODE))), per=str(rng.choice(list(PERIODS))), un=bool(rng.random() < .3),
                 on=[bool(v) for v in rng.random(len(hos)) < .8])
        r = page.evaluate("s=>{node=s.node;need=s.need;mode=s.mode;per=s.per;on=s.on;$('un').checked=s.un;const r=decide();"
                          "return r.none?null:[r.first,r.final,r.mins]}", s)
        slow = 1 / MODE_SPEED[MODE[s["mode"]]]
        t = th[s["per"]]
        listed = capable(hos, s["need"]) & np.array(s["on"])
        if not listed.any():
            assert r is None, s
            continue
        first, final, mins = choose(t[:, s["node"]] * slow, t[:, hos.node] * slow, listed, s["need"], s["un"])
        assert r[:2] == [first, final] and abs(r[2] - mins) < .05, (s, r, first, final, mins)
    page.evaluate("()=>{node=D.towns.indexOf('Jangaon');need='head';mode='auto';per='night';on=D.hospitals.map(()=>true);$('un').checked=false;render()}")
    for lang in ("en", "te", "hi"):
        page.click(f"[data-l={lang}]")
        page.screenshot(path=f"out/page_{lang}.png")
    page.set_viewport_size(dict(width=390, height=800))
    page.click("[data-l=te]")
    page.screenshot(path="out/page_phone.png", full_page=True)
    assert not errors, errors
print("page matches Python on 500 random cases; no page errors")
