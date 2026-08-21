#!/usr/bin/env python3
"""
AI Benchmark Runner
Runs various benchmarks (GPQA Diamond, AIME, MMLU-Pro, LiveCodeBench, SWE-bench) 
with cost tracking using actual API response costs.
"""

import os
import json
import time
import asyncio
import aiohttp
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
import pandas as pd
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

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
    
@dataclass
class TaskResult:
    """Store results for a single task"""
    task_id: str
    correct: bool
    cost: float
    prompt_tokens: int
    completion_tokens: int
    response_time: float
    model_response: str
    expected_answer: str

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
            
            data = {
                'model': model,
                'messages': messages,
                'temperature': temperature,
                'max_tokens': max_tokens
            }
            
            start_time = time.time()
            async with session.post(f'{self.base_url}/chat/completions', 
                                   headers=headers, json=data) as response:
                result = await response.json()
                response_time = time.time() - start_time
                
                if response.status != 200:
                    raise Exception(f"API error: {result}")
                    
                # Add response time to result
                result['response_time'] = response_time
                return result

class BenchmarkRunner:
    """Main benchmark runner"""
    
    def __init__(self, models: List[str]):
        self.models = models
        self.api_client = APIClient()
        self.results = []
        
    async def run_task(self, model: str, task: Dict[str, Any], 
                      benchmark_name: str) -> TaskResult:
        """Run a single benchmark task"""
        # Format messages based on benchmark type
        messages = self._format_messages(benchmark_name, task)
        
        # Get model response
        response = await self.api_client.chat_completion(model, messages)
        
        # Extract cost from usage field
        cost = response['usage'].get('cost', 0.0)
        
        # Check answer
        model_answer = response['choices'][0]['message']['content']
        is_correct = self._check_answer(benchmark_name, model_answer, task['answer'])
        
        return TaskResult(
            task_id=task.get('id', 'unknown'),
            correct=is_correct,
            cost=cost,
            prompt_tokens=response['usage']['prompt_tokens'],
            completion_tokens=response['usage']['completion_tokens'],
            response_time=response['response_time'],
            model_response=model_answer,
            expected_answer=task['answer']
        )
    
    def _format_messages(self, benchmark_name: str, task: Dict[str, Any]) -> List[Dict[str, str]]:
        """Format messages for different benchmark types"""
        if benchmark_name == "GPQA Diamond":
            return [
                {"role": "system", "content": "You are an expert scientist. Answer the following multiple choice question."},
                {"role": "user", "content": f"{task['question']}\n\nChoices:\n{task['choices']}"}
            ]
        elif benchmark_name == "AIME":
            return [
                {"role": "system", "content": "You are an expert mathematician. Solve this problem step by step."},
                {"role": "user", "content": task['problem']}
            ]
        elif benchmark_name == "MMLU-Pro":
            return [
                {"role": "system", "content": "Answer the following multiple choice question from your knowledge."},
                {"role": "user", "content": f"{task['question']}\n\nOptions:\n{task['options']}"}
            ]
        elif benchmark_name == "LiveCodeBench":
            return [
                {"role": "system", "content": "You are an expert programmer. Solve this coding problem."},
                {"role": "user", "content": task['problem_statement']}
            ]
        elif benchmark_name in ["SWE-bench Verified", "SWE-bench Pro"]:
            return [
                {"role": "system", "content": "You are an expert software engineer. Fix the following issue."},
                {"role": "user", "content": f"Repository: {task['repo']}\nIssue: {task['issue_description']}"}
            ]
        else:
            raise ValueError(f"Unknown benchmark: {benchmark_name}")
    
    def _check_answer(self, benchmark_name: str, model_answer: str, expected_answer: str) -> bool:
        """Check if the model's answer is correct"""
        # Simple implementation - can be made more sophisticated
        model_answer = model_answer.strip().lower()
        expected_answer = str(expected_answer).strip().lower()
        
        if benchmark_name in ["GPQA Diamond", "MMLU-Pro"]:
            # For multiple choice, look for the letter
            return expected_answer in model_answer
        elif benchmark_name == "AIME":
            # For math, extract numeric answer
            import re
            numbers = re.findall(r'\d+', model_answer)
            if numbers:
                return numbers[-1] == expected_answer
        else:
            # For coding tasks, more complex evaluation needed
            return expected_answer in model_answer
    
    async def run_benchmark(self, benchmark_name: str, tasks: List[Dict[str, Any]], 
                          model: str) -> BenchmarkResult:
        """Run a complete benchmark"""
        print(f"\nRunning {benchmark_name} with {model}...")
        start_time = datetime.now()
        
        task_results = []
        total_cost = 0.0
        correct_count = 0
        
        for i, task in enumerate(tasks):
            print(f"  Task {i+1}/{len(tasks)}...", end='', flush=True)
            result = await self.run_task(model, task, benchmark_name)
            task_results.append(result)
            total_cost += result.cost
            if result.correct:
                correct_count += 1
            print(f" {'✓' if result.correct else '✗'} (${result.cost:.6f})")
        
        end_time = datetime.now()
        score = (correct_count / len(tasks)) * 100
        
        return BenchmarkResult(
            benchmark_name=benchmark_name,
            model_id=model,
            score=score,
            total_cost=total_cost,
            num_tasks=len(tasks),
            cost_per_task=total_cost / len(tasks),
            start_time=start_time,
            end_time=end_time,
            detailed_results=[vars(r) for r in task_results]
        )
    
    def generate_receipt(self, results: List[BenchmarkResult]) -> str:
        """Generate a detailed receipt"""
        receipt = []
        receipt.append("=" * 80)
        receipt.append("AI BENCHMARK RECEIPT")
        receipt.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        receipt.append("=" * 80)
        receipt.append("")
        
        total_cost = 0.0
        
        for result in results:
            receipt.append(f"Benchmark: {result.benchmark_name}")
            receipt.append(f"Model: {result.model_id}")
            receipt.append(f"Score: {result.score:.1f}%")
            receipt.append(f"Tasks: {result.num_tasks}")
            receipt.append(f"Total Cost: ${result.total_cost:.6f}")
            receipt.append(f"Cost per Task: ${result.cost_per_task:.6f}")
            receipt.append(f"Duration: {(result.end_time - result.start_time).total_seconds():.1f}s")
            receipt.append("-" * 40)
            
            total_cost += result.total_cost
        
        receipt.append("")
        receipt.append(f"TOTAL COST: ${total_cost:.6f}")
        receipt.append("=" * 80)
        
        return "\n".join(receipt)
    
    def generate_results_table(self, results: List[BenchmarkResult]) -> pd.DataFrame:
        """Generate results table with scores and costs"""
        data = []
        for result in results:
            data.append({
                'Benchmark': result.benchmark_name,
                'Model': result.model_id,
                'Score (%)': f"{result.score:.1f}",
                '$/task': f"${result.cost_per_task:.6f}",
                'Total Cost': f"${result.total_cost:.6f}",
                'Tasks': result.num_tasks
            })
        
        return pd.DataFrame(data)
    
    async def run_all_benchmarks(self):
        """Run all benchmarks for all models"""
        # Load benchmark data (placeholder - would load from actual files)
        benchmarks = {
            "GPQA Diamond": self._load_gpqa_tasks(),
            "AIME": self._load_aime_tasks(),
            "MMLU-Pro": self._load_mmlu_tasks(),
            "LiveCodeBench": self._load_livecode_tasks(),
            "SWE-bench Verified": self._load_swe_verified_tasks(),
        }
        
        for model in self.models:
            for benchmark_name, tasks in benchmarks.items():
                if tasks:  # Only run if we have tasks
                    result = await self.run_benchmark(benchmark_name, tasks, model)
                    self.results.append(result)
                    
                    # Save intermediate results
                    self._save_results()
        
        # Generate final reports
        self._generate_final_reports()
    
    def _load_gpqa_tasks(self) -> List[Dict[str, Any]]:
        """Load GPQA Diamond tasks"""
        try:
            with open('data/gpqa_diamond/questions.json', 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print("Warning: GPQA Diamond data not found")
            return []
    
    def _load_aime_tasks(self) -> List[Dict[str, Any]]:
        """Load AIME tasks"""
        try:
            with open('data/aime/problems.json', 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print("Warning: AIME data not found")
            return []
    
    def _load_mmlu_tasks(self) -> List[Dict[str, Any]]:
        """Load MMLU-Pro tasks"""
        try:
            with open('data/mmlu_pro/questions.json', 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print("Warning: MMLU-Pro data not found")
            return []
    
    def _load_livecode_tasks(self) -> List[Dict[str, Any]]:
        """Load LiveCodeBench tasks"""
        try:
            with open('data/livecodebench/problems.json', 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print("Warning: LiveCodeBench data not found")
            return []
    
    def _load_swe_verified_tasks(self) -> List[Dict[str, Any]]:
        """Load SWE-bench Verified tasks"""
        try:
            with open('data/swe_bench_verified/issues.json', 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print("Warning: SWE-bench data not found")
            return []
    
    def _save_results(self):
        """Save intermediate results"""
        with open('results.json', 'w') as f:
            json.dump([vars(r) for r in self.results], f, indent=2, default=str)
    
    def _generate_final_reports(self):
        """Generate final reports"""
        # Generate receipt
        receipt = self.generate_receipt(self.results)
        with open('receipt.txt', 'w') as f:
            f.write(receipt)
        print("\nReceipt saved to receipt.txt")
        
        # Generate results table
        df = self.generate_results_table(self.results)
        df.to_csv('results.csv', index=False)
        print("Results saved to results.csv")
        
        # Print summary
        print("\n" + "=" * 80)
        print(df.to_string(index=False))
        print("=" * 80)

async def main():
    """Main entry point"""
    # Models to test
    models = ["x-ai/grok-4.6", "auto"]
    
    # Create and run benchmark runner
    runner = BenchmarkRunner(models)
    await runner.run_all_benchmarks()

if __name__ == "__main__":
    asyncio.run(main())