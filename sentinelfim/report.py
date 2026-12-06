"""JSON and standalone-HTML report writers."""
from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from typing import Dict

from . import __version__
from .core import Diff


def _summary(diff: Diff) -> Dict[str, int]:
    return {
        "modified": diff.count("modified"),
        "added": diff.count("added"),
        "removed": diff.count("removed"),
        "unchanged": diff.unchanged,
    }


def to_json(diff: Diff, meta: Dict[str, str]) -> str:
    return json.dumps(
        {
            "tool": "SentinelFIM",
            "version": __version__,
            "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "target": meta.get("target"),
            "baseline": meta.get("baseline"),
            "clean": diff.clean,
            "summary": _summary(diff),
            "changes": [c.as_dict() for c in diff.changes],
        },
        indent=2,
    )


_CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#070605;color:#F3EBD3;font:15px/1.5 'Fira Code',Consolas,Menlo,monospace;padding:40px}
.wrap{max-width:980px;margin:auto}
h1{margin:0;font-size:30px;letter-spacing:4px;color:#FFD700}
.sub{color:#8C7F63;margin:4px 0 28px}
.verdict{padding:16px 20px;border-radius:10px;border:1px solid;margin-bottom:24px;font-weight:700;letter-spacing:2px}
.ok{border-color:#FFD700;background:#FFD70014;color:#FFD700}
.bad{border-color:#FF9F1C;background:#FF9F1C14;color:#FF9F1C}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:24px}
.card{background:#0E0C08;border:1px solid #2A2315;border-top:3px solid #D4AF37;border-radius:10px;padding:14px}
.card b{display:block;font-size:28px;color:#FFD700}
.card span{color:#8C7F63;font-size:12px;letter-spacing:2px}
table{width:100%;border-collapse:collapse;background:#0E0C08;border:1px solid #2A2315;border-radius:10px;overflow:hidden}
th{background:#1C170D;color:#D4AF37;text-align:left;font-size:12px;letter-spacing:2px;padding:10px 14px}
td{padding:10px 14px;border-top:1px solid #2A2315;word-break:break-all}
.tag{display:inline-block;padding:2px 10px;border-radius:999px;font-size:11px;letter-spacing:2px;border:1px solid}
.modified{color:#FFB000;border-color:#FFB000}.added{color:#7EE787;border-color:#7EE787}.removed{color:#FF7B72;border-color:#FF7B72}
.h{color:#8C7F63;font-size:12px}
footer{margin-top:28px;color:#8C7F63;font-size:12px}
"""


def to_html(diff: Diff, meta: Dict[str, str]) -> str:
    esc = html.escape
    s = _summary(diff)
    if diff.clean:
        verdict = '<div class="verdict ok">&#10003; INTEGRITY OK &mdash; no changes detected</div>'
    else:
        verdict = (
            f'<div class="verdict bad">&#9888; INTEGRITY VIOLATION &mdash; '
            f'{len(diff.changes)} change(s) detected</div>'
        )
    cards = "".join(
        f'<div class="card"><b>{s[k]}</b><span>{k.upper()}</span></div>'
        for k in ("modified", "added", "removed", "unchanged")
    )
    rows = "".join(
        f'<tr><td><span class="tag {c.kind}">{c.kind.upper()}</span></td>'
        f"<td>{esc(c.path)}</td>"
        f'<td class="h">{esc((c.old_hash or "-")[:16])} &rarr; {esc((c.new_hash or "-")[:16])}</td></tr>'
        for c in diff.changes
    )
    table = (
        f"<table><tr><th>STATUS</th><th>PATH</th><th>HASH (first 16)</th></tr>{rows}</table>"
        if rows
        else ""
    )
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>SentinelFIM report</title><style>{_CSS}</style></head><body><div class=\"wrap\">"
        f"<h1>SENTINELFIM</h1><div class=\"sub\">target: {esc(meta.get('target', '?'))} &nbsp;|&nbsp; "
        f"baseline: {esc(meta.get('baseline', '?'))}</div>"
        f"{verdict}<div class=\"cards\">{cards}</div>{table}"
        f"<footer>generated {generated} by SentinelFIM v{__version__}</footer></div></body></html>"
    )
