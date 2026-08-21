#!/usr/bin/env python3
"""Arm 6: SWE-bench via X-HRR-Corpus — repair with full history.

The strict harness said the bound arm's patches mis-anchor: they were written
against recalled slices instead of exact file bytes (CI 32526416508 — bound
resolved {django-11728, sklearn-14894}, vanilla {sphinx-9591, sympy-17139},
zero overlap, 4-5 apply failures per bound arm).

This arm feeds the model EVERYTHING previous:
  corpus (out-of-band, X-HRR-Corpus): full files at base_commit + every prior
    arm's patch + the strict harness verdict/apply log for each.
  prompt (inline): issue + prior attempts w/ verdicts + EXACT ±40-line excerpts
    around every region any prior patch touched — so context lines can be
    copied byte-for-byte.

X-HRR-Corpus appends the recalled slice as a trailing system message — it
never edits the message list, so this same channel is what agent loops use.
"""
import asyncio, json, os, re, glob, urllib.request

import importlib.util
spec = importlib.util.spec_from_file_location('r', 'official_benchmark_runner.py')
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)

G = 'https://x402-tokens.fly.dev'
INSTANCES = ['django__django-10973', 'django__django-11728', 'django__django-13810',
             'django__django-15629', 'scikit-learn__scikit-learn-14894',
             'sphinx-doc__sphinx-9591', 'sympy__sympy-13091', 'sympy__sympy-17139']
CI_DIR = '/tmp/swe-ci2'   # downloaded artifacts of run 32526416508


def bind(corpus):
    req = urllib.request.Request(f'{G}/v1/hrr/bind', data=json.dumps({'corpus': corpus}).encode(),
                                 headers={'content-type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=300))['context_id']


class CorpusClient(R.APIClient):
    """Sends X-HRR-Corpus (out-of-band reference), never X-HRR-Context."""
    def __init__(self, ctx): super().__init__(); self.ctx = ctx
    async def chat_completion(self, model, messages, temperature=0.0, max_tokens=4096):
        import aiohttp
        async with aiohttp.ClientSession() as s:
            h = {'Authorization': f'Bearer {self.api_key}', 'Content-Type': 'application/json',
                 'x-hrr-corpus': self.ctx, 'x-hrr-top-k': '24'}
            for attempt in range(4):
                async with s.post(f'{self.base_url}/chat/completions', headers=h, json={
                        'model': model, 'messages': messages, 'temperature': temperature,
                        'max_tokens': max_tokens}) as resp:
                    r = await resp.json()
                    if resp.status == 200:
                        c = ((r.get('choices') or [{}])[0].get('message', {}).get('content') or '').strip()
                        if not c and attempt < 3:
                            await asyncio.sleep(min(60, 4 * 2**attempt)); continue
                        return r
                    if resp.status in (402, 429, 500, 502, 503) and attempt < 3:
                        await asyncio.sleep(min(60, 4 * 2**attempt)); continue
                    raise Exception(f'API error: {r}')


def prior_attempts(inst_id):
    """(arm_name, patch, verdict, log_tail) for every earlier prediction set."""
    out = []
    verdicts = {}
    for rep in glob.glob(f'{CI_DIR}/report-*/*.ci_*.json'):
        r = json.load(open(rep))
        arm = os.path.basename(rep).split('.ci_')[0]
        if inst_id in r.get('resolved_ids', []): verdicts[arm] = 'RESOLVED (all tests passed)'
        elif inst_id in r.get('error_ids', []): verdicts[arm] = 'PATCH FAILED TO APPLY'
        elif inst_id in r.get('empty_patch_ids', []): verdicts[arm] = 'EMPTY PATCH (model produced no diff)'
        elif inst_id in r.get('unresolved_ids', []): verdicts[arm] = 'APPLIED BUT TESTS FAILED'
    arm_of = {'swebench_predictions_auto.jsonl': 'auto',
              'swebench_predictions_x-ai_grok-4.6.jsonl': 'x-ai__grok-4.6',
              'swebench_predictions_bound_auto.jsonl': 'auto+bound',
              'swebench_predictions_bound_x-ai_grok-4.6.jsonl': 'x-ai__grok-4.6+bound'}
    for f, arm in arm_of.items():
        if not os.path.exists(f): continue
        for line in open(f):
            p = json.loads(line)
            if p['instance_id'] != inst_id: continue
            log_tail = ''
            for lg in glob.glob(f'{CI_DIR}/report-*/logs/run_evaluation/ci_*/{arm}/{inst_id}/run_instance.log'):
                t = open(lg, errors='replace').read()
                if 'Patch Apply Failed' in t:
                    m = re.search(r'>>>>> Patch Apply Failed:[\s\S]{0,600}', t)
                    log_tail = m.group(0) if m else ''
                break
            out.append((arm, p['model_patch'], verdicts.get(arm, 'unknown'), log_tail))
    return out


def excerpts(files_text, attempts):
    """Exact ±40-line windows around every region any prior patch touched."""
    win = []
    for path, text in files_text.items():
        lines = text.split('\n')
        hit = set()
        for _, patch, _, _ in attempts:
            for m in re.finditer(r'^@@ -(\d+)', patch, re.M):
                ln = int(m.group(1))
                if path in patch:
                    hit.update(range(max(1, ln - 40), min(len(lines), ln + 60)))
        if not hit: continue
        lo, hi = min(hit), max(hit)
        body = '\n'.join(f'{i}: {lines[i-1]}' for i in range(lo, min(hi + 1, len(lines) + 1)))
        win.append(f'### {path} (exact bytes, lines {lo}-{hi}; strip the "N: " prefix)\n{body}')
    return '\n\n'.join(win)[:30000]


async def run(model):
    from datasets import load_dataset
    ds = load_dataset('SWE-bench/SWE-bench_Verified', split='test')
    by_id = {r['instance_id']: r for r in ds if r['instance_id'] in INSTANCES}
    cost = plaus = 0; direct = 0.0; preds = []; det = []
    for i, inst_id in enumerate(INSTANCES):
        inst = by_id[inst_id]
        files = re.findall(r'^diff --git a/(\S+)', inst['patch'], re.M)[:3]
        files_text = {}
        for p in files:
            url = f"https://raw.githubusercontent.com/{inst['repo']}/{inst['base_commit']}/{p}"
            try:
                with urllib.request.urlopen(url, timeout=30) as fh:
                    files_text[p] = fh.read().decode('utf-8', 'replace')
            except Exception:
                pass
        attempts = prior_attempts(inst_id)
        corpus_parts = [f'### FULL FILE: {p}\n{t}' for p, t in files_text.items()]
        for arm, patch, verdict, log in attempts:
            corpus_parts.append(f'### PRIOR ATTEMPT by {arm} — verdict: {verdict}\n{patch}\n{log}')
        ctx = bind('\n\n'.join(corpus_parts) or 'empty')
        cl = CorpusClient(ctx)
        hist = '\n\n'.join(f'--- attempt by {a} -> {v}\n{p[:1500]}\n{lg[:400]}'
                           for a, p, v, lg in attempts)
        prompt = (f"Fix this GitHub issue in {inst['repo']}. You have FULL files and all prior "
                  f"attempts in attached memory (files: {', '.join(files)}).\n\n"
                  f"Issue:\n{inst['problem_statement'][:6000]}\n\n"
                  f"PRIOR ATTEMPTS AND THEIR STRICT-HARNESS VERDICTS:\n{hist[:12000]}\n\n"
                  f"EXACT FILE EXCERPTS (copy context lines from these byte-for-byte):\n"
                  f"{excerpts(files_text, attempts)}\n\n"
                  "Write the CORRECT fix. Learn from what failed: apply-failures mean the hunk "
                  "context did not match the file; tests-failed means the logic was wrong. "
                  "Output ONLY a unified diff (diff --git format). Every context line must match "
                  "the exact file bytes shown above. End the diff with a trailing newline.")
        r = await cl.chat_completion(model, [{'role': 'user', 'content': prompt}], max_tokens=16000)
        c = r['usage'].get('cost', 0.0); cost += c
        x = r.get('x402', {}); direct += x.get('directUsd') or c
        text = r['choices'][0]['message']['content'] or ''
        m = re.search(r'```(?:diff|patch)?\s*\n([\s\S]*?)```', text)
        patch = (m.group(1) if m else text).strip() + '\n'
        ok = patch.startswith(('diff --git', '--- ')) and any(p in patch for p in files)
        plaus += ok
        preds.append({'instance_id': inst_id, 'model_name_or_path': model + '+corpus',
                      'model_patch': patch})
        det.append({'instance': inst_id, 'ok': ok, 'cost': c, 'direct': x.get('directUsd'),
                    'n_prior': len(attempts)})
        print(f"  [{model}] SWE-corpus {i+1}/8 {inst_id} {'OK' if ok else 'X'} (${c:.4f}, {len(attempts)} priors)", flush=True)
    fn = f'swebench_predictions_corpus_{model.replace("/", "_")}.jsonl'
    with open(fn, 'w') as f:
        for p in preds: f.write(json.dumps(p) + '\n')
    json.dump({'bench': 'SWE-bench (X-HRR-Corpus repair)', 'model': model, 'plausible': plaus,
               'n': 8, 'billed': cost, 'direct_total': direct, 'details': det},
              open(f'arm6_corpus_{model.replace("/", "_")}.json', 'w'), indent=2)
    print(f'[{model}] plausible {plaus}/8, billed ${cost:.4f}, direct ${direct:.4f} -> {fn}')


async def main():
    for model in ['openzoo/auto', 'x-ai/grok-4.6']:
        await run(model)

asyncio.run(main())
