#!/usr/bin/env python3
"""Merge clean / archive / official arms + walltime + published refs -> REPORT.md"""
import json, statistics
from pathlib import Path

ARMS = {'clean (v1 harness)': 'benchmark_results_clean.json',
        'archive-attached':   'benchmark_results_archive.json',
        'official-protocol':  'benchmark_results_official.json'}
refs = json.load(open('published_refs.json'))

def key(name):
    for k in refs:
        if k != '_note' and name.lower().startswith(k.lower().split()[0].lower()):
            return k
    return None

rows = {}
for arm, fp in ARMS.items():
    if not Path(fp).exists():
        continue
    for r in json.load(open(fp)):
        lat = [d.get('latency_s') for d in r.get('detailed_results', []) if d.get('latency_s')]
        med = statistics.median(lat) if lat else None
        wall = r.get('duration_seconds') or 0
        rows.setdefault((r['benchmark_name'], r['model_id']), {})[arm] = {
            'score': r['score'], 'n': r['num_tasks'], 'cpt': r['cost_per_task'],
            'wall_s': wall, 'med_task_s': med}

out = ['# openzoo bench report', '',
       '“published” = nearest official anchor; xAI published NO classic academics for grok-4.6,',
       'so the official-protocol grok-4.6 columns here may be the first public measurements.', '']
out.append('| benchmark | model | arm | score | n | $/task | wall(s) | med task(s) | published anchor |')
out.append('|---|---|---|---|---|---|---|---|---|')
for (bench, model), arms in sorted(rows.items()):
    rk = key(bench)
    ref = refs.get(rk) if rk else None
    reftxt = f"{ref['score']}% ({ref['ref_model']})" if ref and ref.get('score') else '—'
    for arm, v in arms.items():
        med = f"{v['med_task_s']:.1f}" if v['med_task_s'] else '—'
        out.append(f"| {bench} | {model} | {arm} | {v['score']:.1f}% | {v['n']} | "
                   f"${v['cpt']:.6f} | {v['wall_s']:.0f} | {med} | {reftxt} |")
out.append('')
out.append(f"_refs note: {refs['_note']}_")
Path('REPORT.md').write_text('\n'.join(out) + '\n')
print('\n'.join(out))
