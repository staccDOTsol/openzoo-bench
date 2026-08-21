#!/usr/bin/env python3
"""
Setup official benchmark repositories and evaluation frameworks
"""

import os
import subprocess
import sys
from pathlib import Path

def run_command(cmd, cwd=None):
    """Run a shell command and return success status"""
    print(f"Running: {cmd}")
    try:
        result = subprocess.run(cmd, shell=True, cwd=cwd, check=True, 
                              capture_output=True, text=True)
        print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error: {e.stderr}")
        return False

def setup_gpqa():
    """Setup GPQA benchmark"""
    print("\n=== Setting up GPQA ===")
    repo_dir = Path("benchmarks/gpqa")
    
    if not repo_dir.exists():
        # Clone GPQA repository
        run_command("git clone https://github.com/idavidrein/gpqa.git benchmarks/gpqa")
    
    # Install GPQA requirements
    if (repo_dir / "requirements.txt").exists():
        run_command(f"pip install -r {repo_dir}/requirements.txt")
    
    print("✓ GPQA setup complete")
    return repo_dir

def setup_mmlu_pro():
    """Setup MMLU-Pro benchmark"""
    print("\n=== Setting up MMLU-Pro ===")
    repo_dir = Path("benchmarks/mmlu-pro")
    
    if not repo_dir.exists():
        # Clone MMLU-Pro repository
        run_command("git clone https://github.com/TIGER-AI-Lab/MMLU-Pro.git benchmarks/mmlu-pro")
    
    # Install requirements
    if (repo_dir / "requirements.txt").exists():
        run_command(f"pip install -r {repo_dir}/requirements.txt")
    
    print("✓ MMLU-Pro setup complete")
    return repo_dir

def setup_livecodebench():
    """Setup LiveCodeBench"""
    print("\n=== Setting up LiveCodeBench ===")
    repo_dir = Path("benchmarks/livecodebench")
    
    if not repo_dir.exists():
        # Clone LiveCodeBench repository
        run_command("git clone https://github.com/LiveCodeBench/LiveCodeBench.git benchmarks/livecodebench")
    
    # Install requirements
    run_command("pip install livecodebench", cwd=repo_dir)
    
    print("✓ LiveCodeBench setup complete")
    return repo_dir

def setup_swebench():
    """Setup SWE-bench"""
    print("\n=== Setting up SWE-bench ===")
    repo_dir = Path("benchmarks/swe-bench")
    
    if not repo_dir.exists():
        # Clone SWE-bench repository
        run_command("git clone https://github.com/princeton-nlp/SWE-bench.git benchmarks/swe-bench")
    
    # Install SWE-bench
    run_command("pip install -e .", cwd=repo_dir)
    
    print("✓ SWE-bench setup complete")
    return repo_dir

def setup_aime():
    """Setup AIME benchmark data"""
    print("\n=== Setting up AIME ===")
    # AIME doesn't have an official repo, but we can download problems
    data_dir = Path("benchmarks/aime")
    data_dir.mkdir(parents=True, exist_ok=True)
    
    # Download AIME problems from AoPS or other sources
    # This would require specific data collection
    print("✓ AIME data directory created")
    return data_dir

def main():
    """Setup all official benchmarks"""
    print("Setting up official benchmark repositories...")
    print("=" * 60)
    
    # Create benchmarks directory
    Path("benchmarks").mkdir(exist_ok=True)
    
    # Setup each benchmark
    repos = {}
    
    try:
        repos['gpqa'] = setup_gpqa()
    except Exception as e:
        print(f"Failed to setup GPQA: {e}")
    
    try:
        repos['mmlu_pro'] = setup_mmlu_pro()
    except Exception as e:
        print(f"Failed to setup MMLU-Pro: {e}")
    
    try:
        repos['livecodebench'] = setup_livecodebench()
    except Exception as e:
        print(f"Failed to setup LiveCodeBench: {e}")
    
    try:
        repos['swebench'] = setup_swebench()
    except Exception as e:
        print(f"Failed to setup SWE-bench: {e}")
    
    try:
        repos['aime'] = setup_aime()
    except Exception as e:
        print(f"Failed to setup AIME: {e}")
    
    # Create a configuration file with repo paths
    config = {
        "benchmark_paths": {k: str(v) for k, v in repos.items()},
        "setup_complete": True
    }
    
    import json
    with open("benchmark_config.json", "w") as f:
        json.dump(config, f, indent=2)
    
    print("\n" + "=" * 60)
    print("✓ Benchmark setup complete!")
    print("✓ Configuration saved to benchmark_config.json")
    print("\nNext steps:")
    print("1. Run official_benchmark_runner.py to execute benchmarks")
    print("2. Results will be saved with cost tracking from API responses")

if __name__ == "__main__":
    main()