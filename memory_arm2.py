#!/usr/bin/env python3
"""ARM 4: bind-as-you-go — RELEVANT memory, bound once, recalled per call.

MMLU-Pro: the official 5-shot exemplar block (~2-3k tokens) is resent on every
question. Here ALL validation exemplars are bound once; the prompt carries only
the question, recall injects same-category exemplars server-side.

SWE-bench: v1 truncated oracle files at 40k chars (models patched blind past
the cut). Here each instance's FULL files are bound to a per-instance context;
the prompt is the issue alone.

Every call also records the gateway's own directUsd/savesVsDirect — the
"woulda charged" comes from the response, not hand math."""
import asyncio, json, os, re, sys, time, urllib.request
from datetime import datetime
import pandas as pd
sys.path.insert(0, '.')
os.environ.pop('BENCH_HRR_CONTEXT', None)
import importlib.util
spec = importlib.util.spec_from_file_location('r', 'official_benchmark_runner.py')
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)

G = 'https://x402-tokens.fly.dev'
def bind(corpus, ctx=None):
    body = {'corpus': corpus}
    if ctx: body['context_id'] = ctx
    req = urllib.request.Request(f'{G}/v1/hrr/bind', data=json.dumps(body).encode(),
                                 headers={'content-type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=180))['context_id']

class Client(R.APIClient):
    def __init__(self, ctx): super().__init__(); self.ctx = ctx
    async def chat_completion(self, model, messages, temperature=0.0, max_tokens=4096):
        import aiohttp
        async with aiohttp.ClientSession() as s:
            h = {'Authorization': f'Bearer {self.api_key}', 'Content-Type': 'application/json',
                 'x-hrr-context': self.ctx}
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

async def mmlu_bound(model, ctx):
    df = pd.read_parquet('benchmarks/mmlu-pro/data/data/test-00000-of-00001.parquet')
    df = df.sample(100, random_state=0).reset_index(drop=True)
    cl = Client(ctx)
    cost = correct = 0; direct = 0.0; det = []
    for i, row in df.iterrows():
        letters = 'ABCDEFGHIJ'[:len(row['options'])]
        opts = '\n'.join(f'{l}. {o}' for l, o in zip(letters, row['options']))
        prompt = (f"Multiple choice about {row['category']}. Relevant worked examples are in "
                  f"your attached memory. Think step by step, end with \"The answer is (X)\".\n\n"
                  f"Question: {row['question']}\nOptions:\n{opts}\nAnswer: Let's think step by step.")
        r = await cl.chat_completion(model, [{'role': 'user', 'content': prompt}], max_tokens=2000)
        c = r['usage'].get('cost', 0.0); cost += c
        x = r.get('x402', {}); direct += x.get('directUsd') or c
        text = r['choices'][0]['message']['content'] or ''
        m = re.findall(r'answer is \(?([A-J])\)?', text)
        got = m[-1].upper() if m else ''
        ok = got == str(row['answer']).strip().upper(); correct += ok
        det.append({'q': int(row['question_id']), 'ok': ok, 'cost': c,
                    'direct': x.get('directUsd'), 'saves': x.get('savesVsDirect'),
                    'latency_s': round(r.get('response_time') or 0, 2)})
        print(f"  [{model}] MMLU-bound {i+1}/100 {'✓' if ok else '✗'} (${c:.4f} vs direct ${x.get('directUsd') or 0:.4f})", flush=True)
    return {'bench': 'MMLU-Pro (bound exemplars)', 'model': model, 'score': correct,
            'n': len(df), 'billed': cost, 'direct_total': direct, 'details': det}

async def swe_bound(model):
    from datasets import load_dataset
    import random as _rnd
    ds = load_dataset('princeton-nlp/SWE-bench_Verified', split='test')
    idx = list(range(len(ds))); _rnd.Random(0).shuffle(idx)
    picks = [ds[j] for j in idx[:8]]
    cost = plaus = 0; direct = 0.0; det = []; preds = []
    for i, inst in enumerate(picks):
        files = re.findall(r'^diff --git a/(\S+)', inst['patch'], re.M)[:3]
        parts = []
        for p in files:
            url = f"https://raw.githubusercontent.com/{inst['repo']}/{inst['base_commit']}/{p}"
            try:
                with urllib.request.urlopen(url, timeout=30) as fh:
                    parts.append(f'### {p}\n' + fh.read().decode('utf-8', 'replace'))  # FULL file
            except Exception:
                pass
        ctx = bind('\n\n'.join(parts) or 'empty')
        cl = Client(ctx)
        prompt = (f"Fix this GitHub issue in {inst['repo']}. The repository files you need are "
                  f"in your attached memory (paths: {', '.join(files)}). Output ONLY a unified "
                  f"diff (diff --git format).\n\nIssue:\n{inst['problem_statement'][:6000]}")
        r = await cl.chat_completion(model, [{'role': 'user', 'content': prompt}], max_tokens=8000)
        c = r['usage'].get('cost', 0.0); cost += c
        x = r.get('x402', {}); direct += x.get('directUsd') or c
        text = r['choices'][0]['message']['content'] or ''
        m = re.search(r'```(?:diff|patch)?\s*\n([\s\S]*?)```', text)
        # strip() would eat the trailing newline `git apply` REQUIRES —
        # "patch unexpectedly ends in middle of line" on every patch (measured
        # in CI run 32525359130: all 32 patch.diff files ended mid-line).
        patch = (m.group(1) if m else text).strip() + '\n'
        ok = patch.startswith(('diff --git', '--- ')) and any(p in patch for p in files)
        plaus += ok
        preds.append({'instance_id': inst['instance_id'], 'model_name_or_path': model + '+bound',
                      'model_patch': patch})
        det.append({'instance': inst['instance_id'], 'ok': ok, 'cost': c,
                    'direct': x.get('directUsd'), 'latency_s': round(r.get('response_time') or 0, 2)})
        print(f"  [{model}] SWE-bound {i+1}/8 {inst['instance_id']} {'✓' if ok else '✗'} (${c:.4f})", flush=True)
    with open(f'swebench_predictions_bound_{model.replace("/", "_")}.jsonl', 'w') as f:
        for p in preds: f.write(json.dumps(p) + '\n')
    return {'bench': 'SWE-bench (bound full files)', 'model': model, 'score': plaus,
            'n': 8, 'billed': cost, 'direct_total': direct, 'details': det}

async def main():
    df = pd.read_parquet('benchmarks/mmlu-pro/data/data/validation-00000-of-00001.parquet')
    parts, buf = [], ''
    for _, e in df.iterrows():
        letters = 'ABCDEFGHIJ'[:len(e['options'])]
        opts = '\n'.join(f'{l}. {o}' for l, o in zip(letters, e['options']))
        buf += (f"[category: {e['category']}]\nQuestion: {e['question']}\nOptions:\n{opts}\n"
                f"Answer: {str(e['cot_content']).replace('A: ', '', 1)}\n\n")
        if len(buf) > 250_000: parts.append(buf); buf = ''
    if buf: parts.append(buf)
    ctx = None
    for p in parts: ctx = bind(p, ctx)
    print('exemplar corpus bound:', ctx, f'({len(parts)} parts)', flush=True)

    out = []
    for model in ['x-ai/grok-4.6', 'auto']:
        out.append(await mmlu_bound(model, ctx))
        out.append(await swe_bound(model))
        json.dump(out, open('memory_arm2_results.json', 'w'), indent=1)
    for r in out:
        print(f"{r['bench']:34} {r['model']:ready:22} " if False else
              f"{r['bench']:34} {r['model']:22} {r['score']}/{r['n']}  billed ${r['billed']:.4f}  gateway-direct ${r['direct_total']:.4f}")
asyncio.run(main())
