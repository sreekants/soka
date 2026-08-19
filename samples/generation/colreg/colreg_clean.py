#!/usr/bin/env python3
"""Post-process COLREG output: drop OCR/roman-numeral junk vertices; repair the
clipped verb lemma 'prescrib'->'prescribe' (and -ib->-ibe). Merge, remap arc
start/end/anchor, drop orphan arcs, keep value=mentions (summed on merge)."""
import csv, os, re
D = "/sessions/amazing-awesome-faraday/mnt/outputs/colreg_output"
DROP = {"ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "xi", "xii",
        "md", "li", "ll", "mm"}
FIXMAP = {"prescrib": "prescribe", "describ": "describe", "subscrib": "subscribe",
          "ascrib": "ascribe", "inscrib": "inscribe"}

def fix_name(nm):
    lc = nm.lower()
    if lc in FIXMAP:
        return FIXMAP[lc]
    if lc.endswith("ib") and len(lc) > 4:      # generic -ib -> -ibe
        return nm + "e"
    return nm

verts = [r for r in csv.DictReader(open(os.path.join(D, "vertices.csv")))]
arcs = [r for r in csv.DictReader(open(os.path.join(D, "arcs.csv")))]

drop_ids, remap, by_name = set(), {}, {}
for v in verts:
    if v["name"].lower() in DROP:
        drop_ids.add(v["id"]); continue
    v["name"] = fix_name(v["name"])
    lc = v["name"].lower()
    if lc in by_name:                          # merge duplicate name
        keep = by_name[lc]
        keep["value"] = "%.1f" % (float(keep["value"]) + float(v["value"]))
        remap[v["id"]] = keep["id"]; drop_ids.add(v["id"])
    else:
        by_name[lc] = v

verts = [v for v in verts if v["id"] not in drop_ids]
out = []
for a in arcs:
    for k in ("start", "end", "anchor"):
        if a[k] and a[k] in remap:
            a[k] = remap[a[k]]
    if a["start"] in drop_ids or a["end"] in drop_ids:
        continue
    if a["anchor"] and a["anchor"] in drop_ids:
        a["anchor"] = ""
    if a["name"].lower() in FIXMAP:
        a["name"] = FIXMAP[a["name"].lower()]
    out.append(a)
arcs = out

with open(os.path.join(D, "vertices.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["id", "guid", "name", "type", "value"])
    for v in verts:
        w.writerow([v["id"], v["guid"], v["name"], v["type"], v["value"]])
with open(os.path.join(D, "arcs.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "graph_id", "name", "type", "guid", "start", "end", "weight", "anchor"])
    for a in arcs:
        w.writerow([a["id"], a["graph_id"], a["name"], a["type"], a["guid"],
                    a["start"], a["end"], a["weight"], a["anchor"]])
print("dropped", len(drop_ids), "vertices ->", len(verts), "vertices,", len(arcs), "arcs")

# re-verify
V = {int(v["id"]): v for v in verts}
bad = sum(1 for a in arcs if int(a["start"]) not in V or int(a["end"]) not in V
          or (a["anchor"] and int(a["anchor"]) not in V))
print("bad_refs", bad, "| roman/junk left:",
      [v["name"] for v in verts if v["name"].lower() in DROP],
      "| prescrib left:", [v["name"] for v in verts if v["name"].lower() == "prescrib"])
