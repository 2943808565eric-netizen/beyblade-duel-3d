#!/usr/bin/env python3
"""Verify 1:1 geometric constant sync between build_sky_overpass_map.py and beyblade_duel_3d.html.

Runs with standard Python 3 (no Blender required).
Exit code 0 if all shared constants match, 1 on any mismatch or parse failure.
"""

import ast
import math
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = os.environ.get("BEYBLADE_WORKSPACE") or os.path.abspath(
    os.path.join(SCRIPT_DIR, "..", "..")
)
PY_PATH = os.path.join(WORKSPACE, "blender_assets", "scripts", "build_sky_overpass_map.py")
HTML_PATH = os.path.join(WORKSPACE, "beyblade_duel_3d.html")


def _safe_eval(node, env):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, str)):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        v = _safe_eval(node.operand, env)
        return v if isinstance(node.op, ast.UAdd) else -v
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
        l, r = _safe_eval(node.left, env), _safe_eval(node.right, env)
        if isinstance(node.op, ast.Add):
            return l + r
        if isinstance(node.op, ast.Sub):
            return l - r
        if isinstance(node.op, ast.Mult):
            return l * r
        return l / r
    if isinstance(node, ast.Name) and node.id in env:
        return env[node.id]
    if isinstance(node, (ast.Tuple, ast.List)):
        return [_safe_eval(e, env) for e in node.elts]
    raise ValueError("Unsupported AST node")


def parse_py_constants(path):
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    tree = ast.parse(src, filename=path)
    vals = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            tgt = node.targets[0]
            try:
                val = _safe_eval(node.value, vals)
            except (ValueError, TypeError, ZeroDivisionError):
                continue
            if isinstance(tgt, ast.Name):
                vals[tgt.id] = val
            elif isinstance(tgt, (ast.Tuple, ast.List)) and isinstance(val, list) and len(tgt.elts) == len(val):
                for el, v in zip(tgt.elts, val):
                    if isinstance(el, ast.Name):
                        vals[el.id] = v
    for name in ("RAMP_UP_PTS", "RAMP_DN_PTS"):
        m = re.search(rf"{name}\s*=\s*\[(.*?)\n\]", src, re.S)
        if m:
            tuples = re.findall(r"\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)", m.group(1))
            vals[name + "_LIT"] = [[float(x) for x in t] for t in tuples]
    return vals


def parse_html_constants(path):
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    vals = {}
    m_block = re.search(r"const SKY_OVERPASS = \(\(\) => \{(.*?)\}\)\(\);", src, re.S)
    if not m_block:
        raise RuntimeError("Could not locate SKY_OVERPASS block in beyblade_duel_3d.html")
    block = m_block.group(1)

    for key in ("C0X", "C0Y", "R0", "R_PIT", "C1X", "C1Y", "R_UNDER", "Z_UNDER", "R1_IN", "R1_OUT", "R1_MID", "Q3X", "Q3Y", "RAMP_UP_HW", "RAMP_DN_HW"):
        m = re.search(rf"\b{key}\s*[:=]\s*(-?\d+(?:\.\d+)?)", block)
        if m:
            vals[key] = float(m.group(1))

    for key in ("UPPER_ANG_MIN", "UPPER_ANG_MAX"):
        m = re.search(rf"\b{key}\s*=\s*(-?\d+(?:\.\d+)?)\s*\*\s*Math\.PI\s*/\s*180", block)
        if m:
            vals[key + "_DEG"] = float(m.group(1))

    m_gaps = re.search(r"LOWER_GAPS\s*:\s*\[(.*?)\]", block, re.S)
    if m_gaps:
        vals["LOWER_GAPS"] = [
            (float(a), float(hw))
            for a, hw in re.findall(r"angle\s*:\s*(-?\d+(?:\.\d+)?)\s*,\s*halfWidth\s*:\s*(-?\d+(?:\.\d+)?)", m_gaps.group(1))
        ]

    for key in ("RAMP_UP_PTS", "RAMP_DN_PTS"):
        m = re.search(rf"{key}\s*:\s*\[(.*?)\n\s*\]", block, re.S)
        if m:
            pts = re.findall(r"\[\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\]", m.group(1))
            vals[key + "_LIT"] = [[float(x) for x in p] for p in pts]

    m_pads = re.search(r"sky_overpass\s*:\s*\{.*?buffPads\s*:\s*\[(.*?)\]", src, re.S)
    if m_pads:
        pads = re.findall(
            r"x\s*:\s*(-?\d+(?:\.\d+)?)\s*,\s*y\s*:\s*(-?\d+(?:\.\d+)?)\s*,\s*tier\s*:\s*(\d+)\s*,\s*kind\s*:\s*'(\w+)'",
            m_pads.group(1),
        )
        vals["BUFF_PADS"] = [(float(x), float(y), int(t), k) for x, y, t, k in pads]

    return vals


def approx_eq(a, b, eps=1e-6):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(float(a), float(b), rel_tol=0.0, abs_tol=eps)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(approx_eq(x, y, eps) for x, y in zip(a, b))
    return a == b


def main():
    py_vals = parse_py_constants(PY_PATH)
    html_vals = parse_html_constants(HTML_PATH)

    checks = [
        ("C0_X", "C0X"),
        ("C0_Y", "C0Y"),
        ("R0", "R0"),
        ("R_PIT", "R_PIT"),
        ("C1_X", "C1X"),
        ("C1_Y", "C1Y"),
        ("R_UNDER", "R_UNDER"),
        ("Z_UNDER", "Z_UNDER"),
        ("R1_IN", "R1_IN"),
        ("R1_OUT", "R1_OUT"),
        ("R1_MID", "R1_MID"),
        ("UPPER_ANG_MIN_DEG", "UPPER_ANG_MIN_DEG"),
        ("UPPER_ANG_MAX_DEG", "UPPER_ANG_MAX_DEG"),
        ("Q3_X", "Q3X"),
        ("Q3_Y", "Q3Y"),
        ("RAMP_UP_HW", "RAMP_UP_HW"),
        ("RAMP_DN_HW", "RAMP_DN_HW"),
        ("RAMP_UP_PTS_LIT", "RAMP_UP_PTS_LIT"),
        ("RAMP_DN_PTS_LIT", "RAMP_DN_PTS_LIT"),
        ("LOWER_GAPS", "LOWER_GAPS"),
        ("BUFF_PADS", "BUFF_PADS"),
    ]

    errors = []
    for py_key, html_key in checks:
        pv = py_vals.get(py_key)
        hv = html_vals.get(html_key)
        if pv is None or hv is None:
            errors.append(f"MISSING  {py_key}={pv!r}  vs  {html_key}={hv!r}")
        elif not approx_eq(pv, hv):
            errors.append(f"MISMATCH {py_key}={pv!r}  vs  {html_key}={hv!r}")
        else:
            print(f"OK       {py_key} == {html_key}")

    if errors:
        print("\nSync check FAILED:")
        for e in errors:
            print("  " + e)
        return 1
    print(f"\nAll {len(checks)} shared Sky Overpass geometry constants are 100% synced.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
