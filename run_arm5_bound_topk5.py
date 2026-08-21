import asyncio, json, re, sys, os
sys.path.insert(0, os.path.expanduser('~/benches')); os.chdir(os.path.expanduser('~/benches'))
import importlib.util, pandas as pd, aiohttp
spec = importlib.util.spec_from_file_location('r', 'official_benchmark_runner.py')
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
CTX = 'ctx_01M0JVT905FC8ZYF0GJJWA08ME'   # the exemplar corpus already bound

async def call(model, prompt, api):
    async with aiohttp.ClientSession() as s:
        h = {'Authorization': f'Bearer {api.api_key}', 'Content-Type': 'application/json',
             'x-hrr-context': CTX, 'x-hrr-top-k': '5'}          # narrow: 5 exemplars, not a net
        for a in range(4):
            async with s.post(f'{api.base_url}/chat/completions', headers=h, json={
                    'model': model, 'messages': [{'role': 'user', 'content': prompt}],
                    'temperature': 0.0, 'max_tokens': 2000}) as resp:
                r = await resp.json()
                if resp.status == 200:
                    c = ((r.get('choices') or [{}])[0].get('message', {}).get('content') or '').strip()
                    if not c and a < 3: await asyncio.sleep(4 * 2**a); continue
                    return r
                if resp.status in (402, 429, 500, 502, 503) and a < 3:
                    await asyncio.sleep(4 * 2**a); continue
                raise Exception(str(r)[:120])

async def main():
    api = R.APIClient()
    df = pd.read_parquet('benchmarks/mmlu-pro/data/data/test-00000-of-00001.parquet')
    df = df.sample(100, random_state=0).reset_index(drop=True).head(25)   # same sample, first 25
    cost = ok = 0; det = []
    for i, row in df.iterrows():
        letters = 'ABCDEFGHIJ'[:len(row['options'])]
        opts = '\n'.join(f'{l}. {o}' for l, o in zip(letters, row['options']))
        p = (f"Multiple choice about {row['category']}. Worked examples are in your attached "
             f"memory. Think step by step, end with \"The answer is (X)\".\n\n"
             f"Question: {row['question']}\nOptions:\n{opts}\nAnswer: Let's think step by step.")
        import time as _t
        t0 = _t.time()
        r = await call('x-ai/grok-4.6', p, api)
        lat = _t.time() - t0
        u = r.get('usage', {}); x = r.get('x402', {}); l = x.get('lecore', {})
        c = u.get('cost', 0.0); cost += c
        t = r['choices'][0]['message']['content'] or ''
        m = re.findall(r'answer is \(?([A-J])\)?', t)
        got = m[-1].upper() if m else ''
        good = got == str(row['answer']).strip().upper(); ok += good
        det.append({'q': int(row['question_id']), 'ok': good, 'cost': c,
                    'prompt_tokens': u.get('prompt_tokens'), 'completion_tokens': u.get('completion_tokens'),
                    'billedUsd': x.get('billedUsd'), 'directUsd': x.get('directUsd'),
                    'saves': x.get('savesVsDirect'), 'slice_tokens': l.get('tokensAfter'),
                    'corpusTokens': l.get('corpusTokens'), 'latency_s': round(lat, 2)})
        print(f"  arm5 {i+1}/25 {'✓' if good else '✗'} (${c:.4f}, in={u.get('prompt_tokens')}, {lat:.1f}s)", flush=True)
    import statistics as _st
    lats = [d['latency_s'] for d in det]; pts = [d['prompt_tokens'] or 0 for d in det]
    summary = {'arm': 'bound+topk5', 'model': 'x-ai/grok-4.6', 'score_pct': ok*4, 'n': 25,
               'cost_per_task': cost/25, 'median_latency_s': _st.median(lats),
               'median_prompt_tokens': _st.median(pts), 'details': det}
    json.dump(summary, open('arm5_results.json', 'w'), indent=1)
    print(f"ARM5 bound+topk5: {ok}/25 = {ok*4}%  ${cost/25:.4f}/task  med_in={_st.median(pts):.0f} tok  med_lat={_st.median(lats):.1f}s")
    print("(official arm: $0.0046/task ~3k in · bound-wide: $0.0136/task ~5-6k in)")
asyncio.run(main())
