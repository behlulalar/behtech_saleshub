"""Asistan testi raporu: modeller yan yana, soru başına beklenen + cevap + puan."""

from __future__ import annotations

import html
from collections import defaultdict
from statistics import mean

LABELS = {"pass": "Doğru", "fail": "Yanlış", "review": "Gözle bak", "error": "Hata"}
PROVIDER_LABELS = {"openai": "OpenAI", "nvidia": "Nemotron", "azure": "Azure"}


def provider_label(spec: str) -> str:
    """"openai" → "OpenAI"; "nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b" → "nemotron-3.5-super-vl-120b-a12b"."""
    base, _, model = spec.partition(":")
    return model.rsplit("/", 1)[-1] if model else PROVIDER_LABELS.get(base, base)


def _e(v: object) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def summarize(results: list[dict]) -> dict[str, dict]:
    by: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        by[r["provider"]].append(r)
    out = {}
    for provider, rows in by.items():
        counts = {k: sum(1 for r in rows if r["verdict"] == k) for k in LABELS}
        auto = counts["pass"] + counts["fail"]
        out[provider] = {
            "model": next((r["model"] for r in rows if r.get("model")), ""),
            "total": len(rows),
            **counts,
            "accuracy": round(100 * counts["pass"] / auto) if auto else None,
            "avg_s": round(mean(r["ms"] for r in rows) / 1000, 1) if rows else 0,
            "max_s": round(max(r["ms"] for r in rows) / 1000, 1) if rows else 0,
            "avg_tokens": round(mean(r["tokens"] for r in rows if r.get("tokens"))) if any(r.get("tokens") for r in rows) else None,
            "style_issues": sum(1 for r in rows if r.get("style")),
        }
    return out


def render_html(report: dict) -> str:
    results = report["results"]
    summary = summarize(results)
    providers = list(summary)
    by_case: dict[str, dict[str, dict]] = defaultdict(dict)
    cases: dict[str, dict] = {}
    for r in results:
        by_case[r["case"]["id"]][r["provider"]] = r
        cases[r["case"]["id"]] = r

    cards = "".join(
        f"""<div class="card"><div class="k">{_e(provider_label(p))}</div><div class="m">{_e(s['model'])}</div>
        <div class="big">{s['pass']}<span>/{s['pass'] + s['fail']}</span></div><div class="m">otomatik doğru</div>
        <div class="row"><b>{s['review']}</b> gözle bak · <b>{s['error']}</b> hata · <b>{s['style_issues']}</b> üslup</div>
        <div class="row"><b>{s['avg_s']} sn</b> ort. · en uzun {s['max_s']} sn · {_e(s['avg_tokens'] or '-')} jeton/ort.</div></div>"""
        for p, s in summary.items()
    )

    rows = []
    for cid in sorted(by_case):
        base = cases[cid]
        cells = []
        for p in providers:
            r = by_case[cid].get(p)
            if not r:
                cells.append("<td></td>")
                continue
            notes = "; ".join(r["reasons"] + r["style"])
            cells.append(
                f"""<td><span class="v {r['verdict']}">{LABELS[r['verdict']]}</span>
                <span class="meta">{r['ms']/1000:.1f} sn · {_e(', '.join(r['tools']) or 'araç yok')}</span>
                <div class="ans">{_e(r['reply'] or r['error'])}</div>{f'<div class="why">{_e(notes)}</div>' if notes else ''}</td>"""
            )
        rows.append(
            f"""<tr><td class="q"><div class="id">{cid} · {_e(base['case']['group'])}</div><div class="qq">{_e(base['case']['question'])}</div>
            <div class="exp">{_e(base['expected'])}</div></td>{''.join(cells)}</tr>"""
        )
    head = "".join(f"<th>{_e(provider_label(p))}</th>" for p in providers)
    return f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Asistan Testi</title><style>
:root{{--bg:#f9fafb;--card:#fff;--ink:#111827;--soft:#4b5563;--line:#e5e7eb;--blue:#1d4ed8;--ok:#15803d;--bad:#b91c1c;--warn:#a16207}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0b0d12;--card:#151821;--ink:#f3f4f6;--soft:#9ca3af;--line:#2f3547;--blue:#8caaec;--ok:#4ade80;--bad:#f87171;--warn:#facc15}}}}
body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 -apple-system,'Segoe UI',Helvetica,Arial,sans-serif}}
main{{max-width:1200px;margin:0 auto;padding:24px 16px}} h1{{font-size:20px;margin:0 0 4px}} .sub{{color:var(--soft);margin-bottom:18px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin-bottom:20px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}} .k{{font-weight:700}} .m{{color:var(--soft);font-size:12px}}
.big{{font-size:30px;font-weight:700;color:var(--blue)}} .big span{{font-size:16px;color:var(--soft)}} .row{{margin-top:6px;font-size:13px;color:var(--soft)}}
.wrap{{overflow-x:auto}} table{{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:12px}}
th,td{{text-align:left;vertical-align:top;padding:10px;border-bottom:1px solid var(--line)}} th{{font-size:12px;color:var(--soft)}}
td.q{{width:28%}} .id{{font-size:11px;color:var(--soft)}} .qq{{font-weight:600}} .exp{{margin-top:6px;font-size:12px;color:var(--blue)}}
.v{{font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;border:1px solid currentColor}} .pass{{color:var(--ok)}} .fail{{color:var(--bad)}} .review{{color:var(--warn)}} .error{{color:var(--bad)}}
.meta{{font-size:11px;color:var(--soft);margin-left:6px}} .ans{{white-space:pre-wrap;margin-top:6px;max-height:260px;overflow:auto}} .why{{margin-top:6px;font-size:12px;color:var(--bad)}}
</style></head><body><main><h1>Asistan testi</h1><div class="sub">{_e(report['generated_at'])} · {len(cases)} soru · test veritabanı kopyası</div>
<div class="cards">{cards}</div><div class="wrap"><table><thead><tr><th>Soru ve beklenen</th>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table></div></main></body></html>"""
