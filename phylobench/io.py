"""Readers for sampled trees (NEXUS with a Translate block, or one Newick per line) and tab-separated trace logs."""
import re

import numpy as np

_COMMENT = re.compile(r"\[[^\]]*\]")
_LENGTH = re.compile(r":[-+0-9.eE]+")
_TREE = re.compile(r"^\s*tree\s+(\S+)\s*=\s*(.*)$", re.I)


def _clades(newick, index_of):
    """The clades of a rooted tree as bit masks over the canonical taxon order (the root clade is left out)."""
    s = _LENGTH.sub("", _COMMENT.sub("", newick)).strip().rstrip(";")
    out = set()
    stack = []
    tok = ""
    for ch in s + ",":
        if ch == "(":
            stack.append(0)
        elif ch in ",)":
            if tok:
                b = 1 << index_of[tok.strip().strip("'\"")]
                tok = ""
                if stack:
                    stack[-1] |= b
            if ch == ")":
                b = stack.pop()
                if stack:
                    out.add(b)
                    stack[-1] |= b
        else:
            tok += ch
    return frozenset(out)


def read_trees(path, taxa=None):
    """Returns (taxa, states, clade_sets). taxa is the sorted list of taxon names; states are the sample numbers."""
    translate = {}
    raw = []
    in_translate = False
    with open(path) as f:
        for line in f:
            stripped = line.strip()
            if in_translate:
                for item in stripped.rstrip(";").split(","):
                    parts = item.split()
                    if len(parts) >= 2:
                        translate[parts[0]] = parts[1].strip("'\"")
                if stripped.endswith(";"):
                    in_translate = False
                continue
            if stripped.lower().startswith("translate"):
                in_translate = True
                continue
            m = _TREE.match(line)
            if m:
                digits = re.sub(r"\D", "", m.group(1))
                raw.append((int(digits) if digits else len(raw), m.group(2)))
            elif stripped.startswith("(") and not translate:
                raw.append((len(raw), stripped))
    if not raw:
        raise ValueError(f"no trees found in {path}")
    if translate:
        names = dict(translate)
    else:
        first = _LENGTH.sub("", _COMMENT.sub("", raw[0][1]))
        names = {t.strip("'\""): t.strip("'\"") for t in re.findall(r"[^(),;\s]+", first)}
    found = sorted(set(names.values()))
    if taxa is None:
        taxa = found
    elif sorted(taxa) != found:
        raise ValueError(f"taxa in {path} do not match the problem's taxa")
    position = {name: k for k, name in enumerate(taxa)}
    index_of = {label: position[name] for label, name in names.items()}
    return taxa, np.array([s for s, _ in raw]), [_clades(t, index_of) for _, t in raw]


def read_log(path):
    """Returns (states, columns) where columns maps a column name to an array."""
    header = None
    rows = []
    with open(path) as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            parts = line.rstrip("\n").split("\t")
            if header is None:
                header = [p for p in parts if p]
                continue
            try:
                rows.append([float(v) for v in parts[: len(header)]])
            except ValueError:
                continue
    if header is None or not rows:
        raise ValueError(f"no samples found in {path}")
    a = np.array(rows)
    return a[:, 0], {name: a[:, k] for k, name in enumerate(header) if k > 0}
