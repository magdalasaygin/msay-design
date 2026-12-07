#!/usr/bin/env python3
"""Convert the Client-01 audit3 dumps into the T1 fixture model (msay-tokens/1, source "figma").

Inputs (read-only):
  --data    folder with primitives.json, theme.json, responsive.json, component.json and styles.json (audit3 dumps)
  --apply3  apply3/vars_styles.json: the wording edits applied to the live file after audit3 (descriptions only)
  --dump4   optional dump4.tsv (V4) to cross-check order, WEB syntax, scopes and values
Output: --out (default: model.json next to this script). The codegen block is codegen.json next to this script
(tailwind.md 14.3, verbatim).

What the conversion does:
  - keeps the Figma API order of every collection (the generator groups variables itself; LESSON L1);
  - colours "#RRGGBB" / "#RRGGBB@a" -> {r, g, b, a} in 0..1 rounded to 4 decimals; "@Collection:name" -> alias;
  - applies the apply3 description edits ("set": the old text must start with head; "replace": the result must
    equal the recorded final text) and the one apply3 scope change: scale/safe-height scopes [] (R2-04, D10);
  - qualifies style bindings (text styles bind Responsive, effect colours Primitives, grids Responsive; L10);
  - adds css.fallback to the font-family primitives (the stacks of their CSS description lines);
  - leaves hidden (false on all 290), paragraph spacing 0, leading trim NONE and blend mode NORMAL out: absent
    means the default.
Exit 0 when the model validates (strict), 1 otherwise, 2 on missing inputs.
"""
import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parents[2]
sys.path.insert(0, str(SKILL / "scripts"))
import cw_common as C  # noqa: E402

SCRATCH = Path(os.environ.get("CLIENT01_SOURCES", "client01-sources"))
FILES = [("primitives", "primitives.json"), ("theme", "theme.json"), ("responsive", "responsive.json"),
         ("component", "component.json")]


def color(raw):
    """'#FF6900' or '#000000@0.1' -> {r, g, b, a}."""
    hexpart, _, alpha = raw.partition("@")
    return C.hex_to_rgba(hexpart, float(alpha) if alpha else 1.0)


def rgba4(c):
    return {k: round(float(c[k]), 4) for k in ("r", "g", "b", "a")}


def value(raw, vtype, where):
    if isinstance(raw, str) and raw.startswith("@"):
        C.parse_ref(raw[1:])                      # raises on an unqualified reference
        return {"alias": raw[1:]}
    if vtype == "COLOR":
        return color(raw)
    if vtype == "FLOAT":
        if not isinstance(raw, (int, float)):
            raise C.CwError("%s: FLOAT value %r" % (where, raw))
        return raw
    if vtype == "STRING":
        return str(raw)
    if vtype == "BOOLEAN":
        return bool(raw)
    raise C.CwError("%s: unknown type %s" % (where, vtype))


def apply_edit(old, edit, log):
    """The new description for one apply3 edit, after its pre-check."""
    if old == edit["text"]:
        log.append("already applied: " + edit["name"])
        return old
    if edit["mode"] == "set":
        if not old.startswith(edit["head"]):
            raise C.CwError("apply3 set %s: the dump text does not start with the recorded head" % edit["name"])
        return edit["text"]
    if edit["mode"] == "replace":
        new = old.replace(edit["from"], edit["to"], 1)
        if new != edit["text"]:
            raise C.CwError("apply3 replace %s: the result differs from the recorded final text" % edit["name"])
        return new
    raise C.CwError("apply3: unknown mode %r" % edit["mode"])


def convert(data_dir, apply3_path):
    data_dir = Path(data_dir)
    edits = C.load_json(apply3_path)
    var_edits = {"VariableID:" + e["id"]: e for e in edits["vars"]}
    style_edits = {e["id"]: e for e in edits["styles"]}
    log, applied = [], 0
    collections, names = [], {}
    for role, fname in FILES:
        d = C.load_json(data_dir / fname)
        coll = d["collection"]
        if coll["name"] != C.COLLECTION_NAME[role]:
            raise C.CwError("%s: collection %s, expected %s" % (fname, coll["name"], C.COLLECTION_NAME[role]))
        variables = []
        for v in sorted(d["vars"], key=lambda x: x["i"]):
            if v.get("otherSyntax"):
                raise C.CwError("%s: other code syntax is not part of the model" % v["name"])
            where = "%s:%s" % (coll["name"], v["name"])
            desc = v["desc"]
            if v["id"] in var_edits:
                e = var_edits.pop(v["id"])
                if e["name"] != v["name"]:
                    raise C.CwError("apply3 id %s names %s, the dump %s" % (e["id"], e["name"], v["name"]))
                desc = apply_edit(desc, e, log)
                applied += 1
            scopes = list(v["scopes"])
            if role == "responsive" and v["name"] == "scale/safe-height":
                scopes = []                            # apply3 tmpl.js: sh.scopes = [] (R2-04, D10)
            out = {"name": v["name"], "type": v["type"], "web": v["web"], "scopes": scopes, "description": desc,
                   "values": {m: value(v["raw"][m], v["type"], where) for m in coll["modes"]}}
            if v.get("hidden"):
                out["hidden"] = True
            if role == "primitives" and v["name"].startswith("font-family/"):
                cls = v["name"].split("/")[1]
                if cls in C.FONT_FALLBACKS:
                    out["css"] = {"fallback": list(C.FONT_FALLBACKS[cls])}
            out["id"] = v["id"]
            variables.append(out)
            names[(coll["name"], v["name"])] = out
        if len(variables) != coll["count"]:
            raise C.CwError("%s: %d variables, the collection says %d" % (fname, len(variables), coll["count"]))
        collections.append({"name": coll["name"], "role": role, "modes": list(coll["modes"]),
                            "hiddenFromPublishing": bool(coll["hiddenFromPublishing"]), "variables": variables,
                            "id": coll["id"]})
    if var_edits:
        raise C.CwError("apply3 edits without a variable: %s" % ", ".join(e["name"] for e in var_edits.values()))

    def qualify(collection, name, what):
        if (collection, name) not in names:
            raise C.CwError("%s: %s:%s does not exist" % (what, collection, name))
        return C.ref(collection, name)

    st = C.load_json(data_dir / "styles.json")
    text_styles = []
    for s in st["text"]:
        desc = s["desc"]
        if s["id"] in style_edits:
            desc = apply_edit(desc, style_edits.pop(s["id"]), log)
            applied += 1
        out = {"name": s["name"], "fontFamily": s["family"], "fontStyle": s["style"], "fontSize": s["size"],
               "lineHeight": dict(s["lineHeight"]), "letterSpacing": dict(s["letterSpacing"]),
               "textCase": s["textCase"], "textDecoration": s["decoration"],
               "bound": {k: qualify("Responsive", s["bound"][k], s["name"])
                         for k in ("fontSize", "fontFamily", "lineHeight", "fontWeight")},
               "description": desc, "id": s["id"]}
        if s.get("paragraphSpacing"):
            out["paragraphSpacing"] = s["paragraphSpacing"]
        if s.get("leadingTrim") not in (None, "NONE"):
            out["leadingTrim"] = s["leadingTrim"]
        text_styles.append(out)
    effect_styles = []
    for e in st["effect"]:
        layers = []
        for x in e["effects"]:
            layer = {"type": x["type"], "visible": x["visible"], "x": x["offset"]["x"], "y": x["offset"]["y"],
                     "blur": x["radius"], "spread": x.get("spread", 0), "color": rgba4(x["color"])}
            if (x.get("bound") or {}).get("color"):
                layer["boundColor"] = qualify("Primitives", x["bound"]["color"], e["name"])
            if x.get("blendMode") not in (None, "NORMAL"):
                layer["blendMode"] = x["blendMode"]
            layers.append(layer)
        desc = e["desc"]
        if e["id"] in style_edits:
            desc = apply_edit(desc, style_edits.pop(e["id"]), log)
            applied += 1
        effect_styles.append({"name": e["name"], "layers": layers, "description": desc, "id": e["id"]})
    grid_styles = []
    for g in st["grid"]:
        grids = []
        for x in g["grids"]:
            lg = {k: x[k] for k in ("pattern", "visible") if k in x}
            lg["color"] = rgba4(x["color"])
            for k in ("alignment", "gutterSize", "count", "offset", "sectionSize"):
                if k in x:
                    lg[k] = x[k]
            bv = {k: qualify("Responsive", n, g["name"]) for k, n in (x.get("boundVariables") or {}).items()}
            if bv:
                lg["boundVariables"] = bv
            grids.append(lg)
        desc = g["desc"]
        if g["id"] in style_edits:
            desc = apply_edit(desc, style_edits.pop(g["id"]), log)
            applied += 1
        grid_styles.append({"name": g["name"], "layoutGrids": grids, "description": desc, "id": g["id"]})
    if style_edits:
        raise C.CwError("apply3 style edits without a style: %s" % ", ".join(style_edits))

    model = {
        "format": C.MODEL_FORMAT,
        "source": "figma",
        "project": {"name": "Client-01", "slug": "client01", "generator": C.GENERATOR},
        "fonts": [
            {"family": "Google Sans Flex", "class": "sans", "source": "figma", "availableInFigma": True,
             "standIn": None, "webLicense": "yes", "roles": ["display", "heading", "body", "label"]},
            {"family": "Google Sans Code", "class": "mono", "source": "figma", "availableInFigma": True,
             "standIn": None, "webLicense": "yes", "roles": ["overline", "mono"]},
        ],
        "collections": collections,
        "textStyles": text_styles,
        "effectStyles": effect_styles,
        "gridStyles": grid_styles,
        "codegen": C.load_json(HERE / "codegen.json"),
        "meta": {"from": "Client-01 audit3 dumps with the apply3 wording edits and the scale/safe-height scope change",
                 "apply3Edits": applied},
    }
    return model, log


def tsv_crosscheck(model, tsv_path):
    """Compare the model with dump4.tsv: order, type, WEB syntax, scopes and values (colours at 4 decimals).
    dump4 predates apply3, so scale/safe-height still has WIDTH_HEIGHT there; that one difference is expected."""
    typ = {"C": "COLOR", "F": "FLOAT", "S": "STRING", "B": "BOOLEAN"}
    rows, cur = [], None
    for line in Path(tsv_path).read_text(encoding="utf-8").split("\n"):
        f = line.split("\t")
        if f[0] == "#C":
            cur = f[1]
        elif f[0] == "V":
            rows.append((cur, f[1], typ[f[2]], f[3], f[4].split("|"), [s for s in f[5].split(",") if s]))
    mine = [(c["name"], v) for c in model["collections"] for v in c["variables"]]
    diffs = []
    if len(rows) != len(mine):
        diffs.append("count %d vs %d" % (len(rows), len(mine)))
    for (cn, nm, ty, web, vals, scopes), (mc, v) in zip(rows, mine):
        key = "%s:%s" % (cn, nm)
        if (cn, nm) != (mc, v["name"]):
            diffs.append("order: %s vs %s:%s" % (key, mc, v["name"]))
            continue
        if ty != v["type"] or web != v["web"]:
            diffs.append("type or syntax: " + key)
        if scopes != v["scopes"] and not (nm == "scale/safe-height" and scopes == ["WIDTH_HEIGHT"]):
            diffs.append("scopes: %s %s vs %s" % (key, scopes, v["scopes"]))
        modes = [c for c in model["collections"] if c["name"] == cn][0]["modes"]
        for m, raw in zip(modes, vals):
            got = v["values"][m]
            if raw.startswith("@"):
                ok = got == {"alias": raw[1:]}
            elif ty == "COLOR":
                want = [round(float(x), 4) for x in raw.split(",")]
                ok = [got[k] for k in "rgba"] == want or (want[3] == 0 and got["a"] == 0)
            elif ty == "FLOAT":
                ok = abs(float(raw) - got) < 1e-9
            else:
                ok = raw == got
            if not ok:
                diffs.append("value: %s %s %r vs %r" % (key, m, raw, got))
    return diffs


def main(argv=None):
    ap = argparse.ArgumentParser(description="Convert the Client-01 audit3 dumps into tests/fixtures/client01/model.json.")
    ap.add_argument("--data", default=str(SCRATCH / "audit3/data"), help="folder with the audit3 JSON dumps")
    ap.add_argument("--apply3", default=str(SCRATCH / "apply3/vars_styles.json"), help="apply3 vars_styles.json")
    ap.add_argument("--dump4", default=None, help="dump4.tsv to cross-check against (optional)")
    ap.add_argument("--out", default=str(HERE / "model.json"), help="output model (default: model.json here)")
    a = ap.parse_args(argv)
    try:
        model, log = convert(a.data, a.apply3)
    except C.CwError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    errs = C.validate_model(model, strict=True)
    counts = {c["name"]: len(c["variables"]) for c in model["collections"]}
    summary = {"variables": counts, "textStyles": len(model["textStyles"]), "effectStyles": len(model["effectStyles"]),
               "gridStyles": len(model["gridStyles"]), "apply3Edits": model["meta"]["apply3Edits"], "notes": log,
               "errors": errs[:10], "errorCount": len(errs)}
    if a.dump4:
        diffs = tsv_crosscheck(model, a.dump4)
        summary["dump4Diffs"] = diffs[:10]
        summary["dump4DiffCount"] = len(diffs)
        errs = errs + diffs
    if not errs:
        C.save_json(a.out, model)
        summary["written"] = a.out
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main())
