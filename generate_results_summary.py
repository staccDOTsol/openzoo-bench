#!/usr/bin/env python3
"""
Generate comprehensive benchmark results summary
"""

import json
import pandas as pd
from datetime import datetime
from pathlib import Path

def load_results():
    """Load benchmark results from JSON"""
    with open('benchmark_results.json', 'r') as f:
        return json.load(f)

def generate_receipt(results):
    """Generate detailed receipt with costs"""
    receipt = []
    receipt.append("=" * 80)
    receipt.append("AI BENCHMARK RECEIPT")
    receipt.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    receipt.append("=" * 80)
    receipt.append("")
    
    # Group by model
    models = {}
    for result in results:
        model = result['model_id']
        if model not in models:
            models[model] = []
        models[model].append(result)
    
    total_cost = 0.0
    
    for model, model_results in models.items():
        receipt.append(f"\nMODEL: {model}")
        receipt.append("=" * 60)
        
        model_total = 0.0
        
        for r in model_results:
            receipt.append(f"\nBenchmark: {r['benchmark_name']}")
            receipt.append(f"Score: {r['score']:.1f}%")
            receipt.append(f"Tasks: {r['num_tasks']}")
            receipt.append(f"Total Cost: ${r['total_cost']:.6f}")
            receipt.append(f"Cost per Task: ${r['cost_per_task']:.6f}")
            receipt.append(f"Duration: {r['duration_seconds']:.1f} seconds")
            
            # Add detailed breakdown for failed tasks
            if r['score'] < 100:
                failed = [d for d in r['detailed_results'] if not d['correct']]
                if failed:
                    receipt.append(f"Failed Tasks: {len(failed)}")
            
            receipt.append("-" * 40)
            model_total += r['total_cost']
        
        receipt.append(f"\nModel Total: ${model_total:.6f}")
        total_cost += model_total
    
    receipt.append("\n" + "=" * 80)
    receipt.append(f"GRAND TOTAL: ${total_cost:.6f}")
    receipt.append("=" * 80)
    
    return "\n".join(receipt)

def generate_summary_table(results):
    """Generate summary table with scores and costs"""
    data = []
    
    for r in results:
        data.append({
            'Benchmark': r['benchmark_name'],
            'Model': r['model_id'],
            'Score (%)': f"{r['score']:.1f}",
            '# Tasks': r['num_tasks'],
            '$/task': f"${r['cost_per_task']:.6f}",
            'Total $': f"${r['total_cost']:.6f}",
            'Time (s)': f"{r['duration_seconds']:.1f}"
        })
    
    df = pd.DataFrame(data)
    return df

def main():
    # Load results
    results = load_results()
    
    # Generate receipt
    receipt = generate_receipt(results)
    with open('benchmark_receipt.txt', 'w') as f:
        f.write(receipt)
    print("✓ Receipt saved to benchmark_receipt.txt")
    
    # Generate summary table
    df = generate_summary_table(results)
    df.to_csv('benchmark_summary.csv', index=False)
    print("✓ Summary saved to benchmark_summary.csv")
    
    # Print to console
    print("\n" + "=" * 80)
    print("BENCHMARK RESULTS SUMMARY")
    print("=" * 80)
    print(df.to_string(index=False))
    print("=" * 80)
    
    # Calculate totals
    total_cost = sum(r['total_cost'] for r in results)
    total_tasks = sum(r['num_tasks'] for r in results)
    
    print(f"\nTotal Cost: ${total_cost:.6f}")
    print(f"Total Tasks: {total_tasks}")
    print(f"Average Cost per Task: ${total_cost/total_tasks:.6f}")
    
    # Note about incomplete results
    if len(results) < 6:  # Expected 3 benchmarks × 2 models
        print("\n⚠️  Note: Results appear incomplete.")
        print("   Expected benchmarks: GPQA Diamond, MMLU-Pro, AIME")
        print("   Expected models: x-ai/grok-4.6, auto")
        print("   Consider re-running with complete MMLU-Pro data now that Git LFS is installed.")

if __name__ == "__main__":
    main()