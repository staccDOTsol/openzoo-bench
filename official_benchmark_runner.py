#!/usr/bin/env python3
"""
Official Benchmark Runner
Integrates with actual benchmark frameworks and tracks costs from API responses
"""

import os
import sys
import json
import time
import asyncio
import aiohttp
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
import pandas as pd
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add benchmark paths to sys.path
with open('benchmark_config.json', 'r') as f:
    benchmark_config = json.load(f)

for path in benchmark_config['benchmark_paths'].values():
    if Path(path).exists():
        sys.path.append(str(Path(path).absolute()))

@dataclass
class BenchmarkResult:
    """Store results for a single benchmark run"""
    benchmark_name: str
    model_id: str
    score: float
    total_cost: float
    num_tasks: int
    cost_per_task: float
    start_time: datetime
    end_time: datetime
    detailed_results: List[Dict[str, Any]] = field(default_factory=list)

class APIClient:
    """Client for interacting with the API"""
    
    def __init__(self):
        self.base_url = os.getenv('OPENAI_API_URL', 'https://x402-tokens.fly.dev/v1')
        self.api_key = os.getenv('OPENAI_API_KEY')
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY not found in environment")
            
    async def chat_completion(self, model: str, messages: List[Dict[str, str]], 
                            temperature: float = 0.0, max_tokens: int = 4096) -> Dict[str, Any]:
        """Make a chat completion request"""
        async with aiohttp.ClientSession() as session:
            headers = {
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json'
            }
            # A/B arm: attach a leCore context to every call (recall slice is
            # injected server-side). Measures memory's interference cost on
            # tasks that do not need it, and its $/task impact.
            if os.getenv('BENCH_HRR_CONTEXT'):
                headers['x-hrr-context'] = os.getenv('BENCH_HRR_CONTEXT')
            
            data = {
                'model': model,
                'messages': messages,
                'temperature': temperature,
                'max_tokens': max_tokens
            }
            
            start_time = time.time()
            # Transient statuses retry with backoff: a cold key-resolution race
            # 402'd ALL 260 calls of the previous run in one burst.
            for attempt in range(4):
                async with session.post(f'{self.base_url}/chat/completions',
                                       headers=headers, json=data) as response:
                    result = await response.json()
                    if response.status == 200:
                        # AN EMPTY ANSWER IS NOT A SUCCESS. Bound-context asks
                        # have returned HTTP 200 with content "" (observed on
                        # deepseek); a harness that accepts it records a wrong
                        # answer that was never given. Retry with exponential
                        # backoff; only a NON-empty 200 returns.
                        content = ((result.get('choices') or [{}])[0]
                                   .get('message', {}).get('content') or '').strip()
                        if not content and attempt < 3:
                            await asyncio.sleep(min(60, 4 * (2 ** attempt)))
                            continue
                        result['response_time'] = time.time() - start_time
                        return result
                    if response.status in (402, 429, 500, 502, 503) and attempt < 3:
                        await asyncio.sleep(min(60, 4 * (2 ** attempt)))
                        continue
                    raise Exception(f"API error: {result}")

class OfficialBenchmarkRunner:
    """Runner that integrates with official benchmark frameworks"""
    
    def __init__(self, models: List[str]):
        self.models = models
        self.api_client = APIClient()
        self.results = []
        self.benchmark_config = benchmark_config
        
    # ------------------------------------------------------------------ helpers

    @staticmethod
    def _pick_letter(text: str, letters: str) -> str:
        """Extract the model's chosen option letter. Prefers an explicit
        'Answer: X' (we ask for it); falls back to the last standalone letter.
        Substring-in-text grading is what scored below random last run."""
        import re
        t = str(text or '')
        m = re.findall(r'[Aa]nswer\s*(?:is)?[:\s]*\(?([%s])\)?' % letters, t)
        if m:
            return m[-1].upper()
        m = re.findall(r'\b([%s])\b' % letters, t.upper())
        return m[-1] if m else ''

    def _result(self, name, model, correct, n, cost, t0, details):
        return BenchmarkResult(
            benchmark_name=name, model_id=model,
            score=(correct / n * 100) if n else 0.0,
            total_cost=cost, num_tasks=n,
            cost_per_task=(cost / n) if n else 0.0,
            start_time=t0, end_time=datetime.now(),
            detailed_results=details)

    # ------------------------------------------------------------------ GPQA

    async def run_gpqa(self, model: str) -> BenchmarkResult:
        """GPQA Diamond, real CSV. The dataset ships correct + 3 incorrect
        answers WITHOUT letters — the harness must shuffle them into options
        (seeded, reproducible) and remember where the correct one landed.
        The previous version read nonexistent A/B/C/D columns, showed the
        model four BLANK options, then substring-matched the answer TEXT
        against a single returned letter: sub-random by construction."""
        import csv, random
        print(f"\n=== Running GPQA Diamond with {model} ===")
        t0 = datetime.now()
        path = Path('benchmarks/gpqa/dataset/gpqa_diamond.csv')
        rows = list(csv.DictReader(open(path, encoding='utf-8')))   # all 198 — full Diamond set

        cost, correct, details = 0.0, 0, []
        for i, q in enumerate(rows):
            print(f"  [{model}] GPQA {i+1}/{len(rows)}...", end='', flush=True)
            opts = [q['Correct Answer'], q['Incorrect Answer 1'],
                    q['Incorrect Answer 2'], q['Incorrect Answer 3']]
            rng = random.Random(1000 + i)           # per-question, reproducible
            rng.shuffle(opts)
            gold = 'ABCD'[opts.index(q['Correct Answer'])]
            body = q['Question'] + '\n\n' + '\n'.join(
                f'{l}) {o}' for l, o in zip('ABCD', opts))
            messages = [
                {'role': 'system', 'content':
                 'You are an expert scientist. Reason briefly, then end your '
                 'reply with exactly: Answer: <letter>'},
                {'role': 'user', 'content': body}]
            try:
                r = await self.api_client.chat_completion(model, messages, max_tokens=2000)
            except Exception as e:
                print(f' ! ({str(e)[:40]})'); details.append({'q': i, 'error': str(e)[:120]}); continue
            c = r['usage'].get('cost', 0.0); cost += c
            got = self._pick_letter(r['choices'][0]['message']['content'], 'ABCD')
            ok = got == gold
            correct += ok
            details.append({'question_id': i, 'correct': ok, 'cost': c, 'latency_s': round(r.get('response_time') or 0, 2),
                            'model_answer': got, 'correct_answer': gold})
            print(f" {'✓' if ok else '✗'} (${c:.6f})")
        return self._result('GPQA Diamond', model, correct, len(rows), cost, t0, details)

    # ------------------------------------------------------------------ MMLU-Pro

    async def run_mmlu_pro(self, model: str) -> BenchmarkResult:
        """MMLU-Pro from the real parquet (12,032 rows; options list + answer
        letter, up to 10 options). Fixed 50-question sample, seed 0."""
        print(f"\n=== Running MMLU-Pro with {model} ===")
        t0 = datetime.now()
        df = pd.read_parquet('benchmarks/mmlu-pro/data/data/test-00000-of-00001.parquet')
        df = df.sample(100, random_state=0).reset_index(drop=True)
        # OFFICIAL PROTOCOL: 5-shot CoT, exemplars drawn from the validation
        # split of the SAME category, answered with their cot_content, and the
        # final answer requested as 'The answer is (X)' — TIGER-Lab's own
        # template. Zero-shot numbers are not comparable to the leaderboard.
        val = pd.read_parquet('benchmarks/mmlu-pro/data/data/validation-00000-of-00001.parquet')
        def few_shot(category):
            ex = val[val['category'] == category].head(5)
            parts = []
            for _, e in ex.iterrows():
                letters_e = 'ABCDEFGHIJ'[:len(e['options'])]
                opts = '\n'.join(f'{l}. {o}' for l, o in zip(letters_e, e['options']))
                cot = str(e['cot_content']).replace('A: ', '', 1)
                parts.append(f"Question: {e['question']}\nOptions:\n{opts}\nAnswer: {cot}")
            return '\n\n'.join(parts)

        cost, correct, details = 0.0, 0, []
        for i, row in df.iterrows():
            print(f"  [{model}] MMLU-Pro {i+1}/{len(df)}...", end='', flush=True)
            opts = list(row['options'])
            letters = 'ABCDEFGHIJ'[:len(opts)]
            gold = str(row['answer']).strip().upper()
            opts_block = '\n'.join(f'{l}. {o}' for l, o in zip(letters, opts))
            prompt = (
                f"The following are multiple choice questions (with answers) about "
                f"{row['category']}. Think step by step and then output the answer "
                f"in the format of \"The answer is (X)\" at the end.\n\n"
                f"{few_shot(row['category'])}\n\n"
                f"Question: {row['question']}\nOptions:\n{opts_block}\n"
                f"Answer: Let's think step by step.")
            messages = [{'role': 'user', 'content': prompt}]
            try:
                r = await self.api_client.chat_completion(model, messages, max_tokens=2000)
            except Exception as e:
                print(f' ! ({str(e)[:40]})'); details.append({'q': i, 'error': str(e)[:120]}); continue
            c = r['usage'].get('cost', 0.0); cost += c
            import re as _re
            text_out = r['choices'][0]['message']['content'] or ''
            m_off = _re.findall(r'answer is \(?([A-J])\)?', text_out)
            got = m_off[-1].upper() if m_off else self._pick_letter(text_out, letters)
            ok = got == gold
            correct += ok
            details.append({'question_id': int(row['question_id']), 'subject': row['category'],
                            'correct': ok, 'cost': c, 'latency_s': round(r.get('response_time') or 0, 2), 'model_answer': got, 'correct_answer': gold})
            print(f" {'✓' if ok else '✗'} (${c:.6f})")
        return self._result('MMLU-Pro', model, correct, len(df), cost, t0, details)

    # ------------------------------------------------------------------ AIME

    async def run_aime(self, model: str) -> BenchmarkResult:
        """AIME 2024, all 30 problems, VERBATIM from Maxwell-Jia/AIME_2024.
        The previous version hand-authored 5 problems with a WRONG answer key
        (verified: two of grok's 'failures' were correct answers). Never author
        benchmark keys; if the dataset cannot load, fail loudly."""
        import re
        from datasets import load_dataset
        print(f"\n=== Running AIME 2024 with {model} ===")
        t0 = datetime.now()
        ds = load_dataset('Maxwell-Jia/AIME_2024', split='train')

        cost, correct, details = 0.0, 0, []
        for i, p in enumerate(ds):
            print(f"  [{model}] AIME {i+1}/{len(ds)}...", end='', flush=True)
            messages = [
                {'role': 'system', 'content':
                 'Solve this AIME problem. The answer is an integer 0-999. '
                 'Show your work, then give the final answer as \\boxed{N}.'},
                {'role': 'user', 'content': str(p['Problem'])}]
            try:
                r = await self.api_client.chat_completion(model, messages, max_tokens=8000)
            except Exception as e:
                print(f' ! ({str(e)[:40]})'); details.append({'id': p['ID'], 'error': str(e)[:120]}); continue
            c = r['usage'].get('cost', 0.0); cost += c
            text = r['choices'][0]['message']['content'] or ''
            m = re.findall(r'boxed\{(\d+)\}', text) or re.findall(r'\b(\d{1,3})\b', text)
            got = m[-1] if m else ''
            gold = str(int(p['Answer']))
            ok = got == gold
            correct += ok
            details.append({'problem_id': str(p['ID']), 'correct': ok, 'cost': c, 'latency_s': round(r.get('response_time') or 0, 2),
                            'model_answer': got, 'expected': gold})
            print(f" {'✓' if ok else '✗'} (${c:.6f})")
        return self._result('AIME 2024', model, correct, len(ds), cost, t0, details)

    # ------------------------------------------------------------------ LiveCodeBench

    async def run_livecodebench(self, model: str) -> BenchmarkResult:
        """LiveCodeBench code_generation_lite, newest slice (test6.jsonl =
        post-cutoff problems, the contamination-resistant end). stdin/stdout
        problems only, graded by ACTUALLY EXECUTING the generated program
        against the dataset's test cases. 12 problems."""
        import re, json as _json, base64, zlib, pickle, subprocess, tempfile
        from huggingface_hub import hf_hub_download
        print(f"\n=== Running LiveCodeBench with {model} ===")
        t0 = datetime.now()
        fp = hf_hub_download('livecodebench/code_generation_lite', 'test6.jsonl', repo_type='dataset')
        import random as _rnd
        allp = []
        with open(fp, encoding='utf-8') as f:
            for line in f:
                row = _json.loads(line)
                try:
                    pub = _json.loads(row.get('public_test_cases') or '[]')
                except Exception:
                    pub = []
                if not pub:
                    continue
                kind = pub[0].get('testtype')
                if not all(t.get('testtype') == kind for t in pub):
                    continue
                tests = list(pub)
                priv_raw = row.get('private_test_cases') or ''
                try:
                    tests += _json.loads(priv_raw)
                except Exception:
                    try:
                        tests += _json.loads(pickle.loads(zlib.decompress(base64.b64decode(priv_raw))))
                    except Exception:
                        pass
                # FULL test suite — an 8-test cap can pass a wrong solution.
                allp.append({'title': row['question_title'],
                             'content': row['question_content'],
                             'starter': row.get('starter_code') or '',
                             'kind': kind, 'tests': tests})
        _rnd.Random(0).shuffle(allp)
        probs = allp[:24]     # seeded sample across BOTH stdin and functional

        def run_case(code, stdin, timeout=6):
            with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False) as tf:
                tf.write(code); path = tf.name
            try:
                out = subprocess.run([sys.executable, path], input=stdin, text=True,
                                     capture_output=True, timeout=timeout)
                return out.stdout
            except Exception:
                return None
            finally:
                try: os.unlink(path)
                except OSError: pass

        def run_functional(code, starter, tc, timeout=10):
            """LCB functional grading: instantiate Solution, call the starter
            method with json-decoded args (one per input line), compare the
            json-encoded return to the expected output."""
            m = re.search(r'def\s+(\w+)\s*\(', starter or '')
            if not m:
                return False
            args_src = '[' + ','.join(l for l in tc.get('input', '').split('\n') if l.strip()) + ']'
            harness = (
                code + '\n\nimport json as _j\n'
                f'_args = _j.loads({args_src!r})\n'
                f'_r = Solution().{m.group(1)}(*_args)\n'
                'print(_j.dumps(_r))\n')
            got = run_case(harness, '', timeout)
            if got is None:
                return False
            try:
                return _json.loads(got.strip()) == _json.loads(tc.get('output', 'null'))
            except Exception:
                return got.strip() == str(tc.get('output', '')).strip()

        cost, correct, details = 0.0, 0, []
        for i, p in enumerate(probs):
            print(f"  [{model}] LCB {i+1}/{len(probs)}...", end='', flush=True)
            if p['kind'] == 'functional':
                sysmsg = ('Solve by completing the given starter code (class Solution). '
                          'Return ONLY a single ```python code block containing the full class.')
                user = p['content'] + '\n\nStarter code:\n```python\n' + p['starter'] + '\n```'
            else:
                sysmsg = ('Write a complete Python program reading from stdin and writing to '
                          'stdout. Return ONLY a single ```python code block.')
                user = p['content']
            messages = [{'role': 'system', 'content': sysmsg},
                        {'role': 'user', 'content': user}]
            try:
                r = await self.api_client.chat_completion(model, messages, max_tokens=4000)
            except Exception as e:
                print(f' ! ({str(e)[:40]})'); details.append({'title': p['title'], 'error': str(e)[:120]}); continue
            c = r['usage'].get('cost', 0.0); cost += c
            text = r['choices'][0]['message']['content'] or ''
            m = re.search(r'```(?:python)?\s*\n([\s\S]*?)```', text)
            code = m.group(1) if m else text
            passed = 0
            for tc in p['tests']:
                if p['kind'] == 'functional':
                    ok_tc = run_functional(code, p['starter'], tc)
                else:
                    got = run_case(code, tc.get('input', ''))
                    ok_tc = got is not None and got.strip() == str(tc.get('output', '')).strip()
                passed += bool(ok_tc)
            ok = p['tests'] and passed == len(p['tests'])
            correct += bool(ok)
            details.append({'title': p['title'], 'correct': bool(ok), 'cost': c, 'latency_s': round(r.get('response_time') or 0, 2),
                            'tests_passed': f'{passed}/{len(p["tests"])}'})
            print(f" {'✓' if ok else '✗'} ({passed}/{len(p['tests'])} tests, ${c:.6f})")
        return self._result('LiveCodeBench (test6, full suites)', model, correct, len(probs), cost, t0, details)

    # ------------------------------------------------------------------ SWE-bench

    async def run_swebench(self, model: str) -> BenchmarkResult:
        """SWE-bench Verified, 8 instances, ORACLE-file setting: the model sees
        the issue plus the current contents of the files the gold patch touches
        (fetched at base_commit), and must emit a unified diff. Predictions are
        saved in the official format; scoring here is 'plausible patch'
        (parses as a diff touching a gold file) with the honest label — the
        resolved-rate requires the docker harness, which predictions.jsonl
        feeds directly."""
        import re, json as _json, urllib.request
        from datasets import load_dataset
        print(f"\n=== Running SWE-bench Verified (oracle, patch-gen) with {model} ===")
        t0 = datetime.now()
        ds = load_dataset('princeton-nlp/SWE-bench_Verified', split='test')
        idx = list(range(len(ds)))
        import random as _rnd; _rnd.Random(0).shuffle(idx)
        picks = [ds[j] for j in idx[:8]]

        def gold_files(patch):
            return re.findall(r'^diff --git a/(\S+)', patch, re.M)

        def fetch(repo, commit, path):
            url = f'https://raw.githubusercontent.com/{repo}/{commit}/{path}'
            try:
                with urllib.request.urlopen(url, timeout=30) as r:
                    return r.read().decode('utf-8', 'replace')[:40_000]
            except Exception:
                return ''

        preds_path = Path(f'swebench_predictions_{model.replace("/", "_")}.jsonl')
        preds = []
        cost, correct, details = 0.0, 0, []
        for i, inst in enumerate(picks):
            print(f"  [{model}] SWE {i+1}/{len(picks)} {inst['instance_id']}...", end='', flush=True)
            files = gold_files(inst['patch'])[:3]
            ctx = '\n\n'.join(f'### {p}\n```python\n{fetch(inst["repo"], inst["base_commit"], p)}\n```'
                              for p in files)
            messages = [
                {'role': 'system', 'content':
                 'You are fixing a real GitHub issue. Output ONLY a unified diff '
                 '(diff --git format) that fixes the issue. No prose.'},
                {'role': 'user', 'content':
                 f'Issue in {inst["repo"]}:\n{inst["problem_statement"][:6000]}\n\n'
                 f'Relevant files at {inst["base_commit"][:12]}:\n{ctx}'}]
            try:
                r = await self.api_client.chat_completion(model, messages, max_tokens=8000)
            except Exception as e:
                print(f' ! ({str(e)[:40]})'); details.append({'instance': inst['instance_id'], 'error': str(e)[:120]}); continue
            c = r['usage'].get('cost', 0.0); cost += c
            text = r['choices'][0]['message']['content'] or ''
            m = re.search(r'```(?:diff|patch)?\s*\n([\s\S]*?)```', text)
            # git apply REQUIRES a trailing newline; strip() alone fails every
            # patch with "patch unexpectedly ends in middle of line" (CI run
            # 32525359130).
            patch = (m.group(1) if m else text).strip() + '\n'
            plausible = patch.startswith(('diff --git', '--- ')) and any(p in patch for p in files)
            correct += bool(plausible)
            preds.append({'instance_id': inst['instance_id'],
                          'model_name_or_path': model, 'model_patch': patch})
            details.append({'instance': inst['instance_id'], 'plausible_patch': bool(plausible),
                            'cost': c, 'latency_s': round(r.get('response_time') or 0, 2), 'note': 'resolved-rate needs docker harness on predictions.jsonl'})
            print(f" {'✓' if plausible else '✗'} plausible (${c:.6f})")
        with open(preds_path, 'w') as f:
            for p in preds:
                f.write(_json.dumps(p) + '\n')
        print(f"  [{model}] predictions saved -> {preds_path} (feed to swebench.harness.run_evaluation)")
        return self._result('SWE-bench Verified (plausible-patch*, 8 oracle)', model,
                            correct, len(picks), cost, t0, details)

    async def run_all_benchmarks(self):
        """Run all benchmarks for all models in parallel"""
        
        print("\n" + "=" * 80)
        print("STARTING PARALLEL BENCHMARK EXECUTION")
        print(f"Models: {', '.join(self.models)}")
        print("=" * 80)
        
        # Create all benchmark tasks for parallel execution
        tasks = []
        
        for model in self.models:
            # Run each benchmark for this model
            tasks.append(self._run_benchmark_with_error_handling(self.run_gpqa, model, "GPQA"))
            tasks.append(self._run_benchmark_with_error_handling(self.run_mmlu_pro, model, "MMLU-Pro"))
            tasks.append(self._run_benchmark_with_error_handling(self.run_aime, model, "AIME"))
            tasks.append(self._run_benchmark_with_error_handling(self.run_livecodebench, model, "LiveCodeBench"))
            tasks.append(self._run_benchmark_with_error_handling(self.run_swebench, model, "SWE-bench"))
        
        # Execute all benchmarks in parallel
        print(f"\nRunning {len(tasks)} benchmark tasks in parallel...")
        results = await asyncio.gather(*tasks)
        
        # Collect results
        for result in results:
            if result is not None:
                self.results.append(result)
                # Save intermediate results
                self._save_results()
        
        # Generate final reports
        self._generate_final_reports()
    
    async def _run_benchmark_with_error_handling(self, benchmark_func, model, benchmark_name):
        """Run a benchmark with error handling"""
        try:
            return await benchmark_func(model)
        except Exception as e:
            print(f"\nError running {benchmark_name} with {model}: {e}")
            return None
    
    def _save_results(self):
        """Save intermediate results"""
        results_data = []
        for r in self.results:
            result_dict = {
                'benchmark_name': r.benchmark_name,
                'model_id': r.model_id,
                'score': r.score,
                'total_cost': r.total_cost,
                'num_tasks': r.num_tasks,
                'cost_per_task': r.cost_per_task,
                'start_time': r.start_time.isoformat(),
                'end_time': r.end_time.isoformat(),
                'duration_seconds': (r.end_time - r.start_time).total_seconds(),
                'detailed_results': r.detailed_results
            }
            results_data.append(result_dict)
            
        with open('benchmark_results.json', 'w') as f:
            json.dump(results_data, f, indent=2)
    
    def _generate_final_reports(self):
        """Generate final reports and receipt"""
        
        # Generate results table
        df_data = []
        for r in self.results:
            df_data.append({
                'Benchmark': r.benchmark_name,
                'Model': r.model_id,
                'Score (%)': f"{r.score:.1f}",
                '$/task': f"${r.cost_per_task:.6f}",
                'Total Cost': f"${r.total_cost:.6f}",
                'Tasks': r.num_tasks
            })
        
        df = pd.DataFrame(df_data)
        df.to_csv('benchmark_results.csv', index=False)
        
        # Generate receipt
        receipt = []
        receipt.append("=" * 80)
        receipt.append("AI BENCHMARK RECEIPT")
        receipt.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        receipt.append("=" * 80)
        receipt.append("")
        
        total_cost = 0.0
        
        for r in self.results:
            receipt.append(f"Benchmark: {r.benchmark_name}")
            receipt.append(f"Model: {r.model_id}")
            receipt.append(f"Score: {r.score:.1f}%")
            receipt.append(f"Tasks: {r.num_tasks}")
            receipt.append(f"Total Cost: ${r.total_cost:.6f}")
            receipt.append(f"Cost per Task: ${r.cost_per_task:.6f}")
            receipt.append(f"Duration: {(r.end_time - r.start_time).total_seconds():.1f}s")
            receipt.append("-" * 40)
            
            total_cost += r.total_cost
        
        receipt.append("")
        receipt.append(f"TOTAL COST: ${total_cost:.6f}")
        receipt.append("=" * 80)
        
        receipt_text = "\n".join(receipt)
        with open('benchmark_receipt.txt', 'w') as f:
            f.write(receipt_text)
        
        # Print summary
        print("\n" + "=" * 80)
        print("BENCHMARK RESULTS SUMMARY")
        print("=" * 80)
        print(df.to_string(index=False))
        print("=" * 80)
        print(f"Total Cost: ${total_cost:.6f}")
        print("=" * 80)
        print("\n✓ Results saved to benchmark_results.csv")
        print("✓ Receipt saved to benchmark_receipt.txt")
        print("✓ Detailed results saved to benchmark_results.json")

async def main():
    """Main entry point"""
    models = ["x-ai/grok-4.6", "auto"]
    
    runner = OfficialBenchmarkRunner(models)
    await runner.run_all_benchmarks()

if __name__ == "__main__":
    asyncio.run(main())