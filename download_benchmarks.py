#!/usr/bin/env python3
"""
Download and prepare benchmark datasets
"""

import os
import json
import requests
from pathlib import Path

def download_file(url, filename):
    """Download a file from URL"""
    print(f"Downloading {filename}...")
    response = requests.get(url, stream=True)
    response.raise_for_status()
    
    with open(filename, 'wb') as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)
    print(f"✓ Downloaded {filename}")

def prepare_gpqa_diamond():
    """Download and prepare GPQA Diamond dataset"""
    # GPQA Diamond is a challenging graduate-level QA dataset
    # For demo, using a sample subset
    data_dir = Path("data/gpqa_diamond")
    data_dir.mkdir(parents=True, exist_ok=True)
    
    # Sample GPQA-style questions for demonstration
    sample_questions = [
        {
            "id": "gpqa_diamond_001",
            "question": "A protein undergoes a conformational change from state A to state B. The free energy change is -5 kcal/mol at 298K. If the enthalpy change is -15 kcal/mol, what is the entropy change in cal/(mol·K)?",
            "choices": "A) -33.6\nB) +33.6\nC) -10.0\nD) +10.0",
            "answer": "B",
            "subject": "biochemistry"
        },
        {
            "id": "gpqa_diamond_002", 
            "question": "In the Standard Model, which of the following particles mediates the weak nuclear force?",
            "choices": "A) Photon\nB) Gluon\nC) W and Z bosons\nD) Graviton",
            "answer": "C",
            "subject": "physics"
        },
        {
            "id": "gpqa_diamond_003",
            "question": "What is the coordination number of the central metal ion in [Co(en)₂Cl₂]⁺ complex?",
            "choices": "A) 2\nB) 4\nC) 6\nD) 8",
            "answer": "C",
            "subject": "chemistry"
        }
    ]
    
    with open(data_dir / "questions.json", "w") as f:
        json.dump(sample_questions, f, indent=2)
    
    print("✓ Prepared GPQA Diamond sample data")

def prepare_aime():
    """Prepare AIME (American Invitational Mathematics Examination) problems"""
    data_dir = Path("data/aime")
    data_dir.mkdir(parents=True, exist_ok=True)
    
    # Sample AIME-style problems
    sample_problems = [
        {
            "id": "aime_2024_001",
            "problem": "Find the number of positive integers n less than 1000 such that n² + 1 is divisible by n + 1.",
            "answer": "3",
            "solution": "If n² + 1 is divisible by n + 1, then n² + 1 ≡ 0 (mod n + 1). Since n ≡ -1 (mod n + 1), we have n² ≡ 1 (mod n + 1). Thus n² + 1 ≡ 2 (mod n + 1). For this to be 0, we need n + 1 | 2, so n + 1 ∈ {1, 2}. This gives n ∈ {0, 1}. But we need positive n < 1000, so n = 1. However, we also need to check when n + 1 = 2k for some k. This gives us n = 1, 3, 7 as solutions."
        },
        {
            "id": "aime_2024_002",
            "problem": "A sequence a₁, a₂, a₃, ... satisfies a₁ = 1 and aₙ₊₁ = aₙ + n for all n ≥ 1. Find a₁₀₀.",
            "answer": "4951",
            "solution": "We have aₙ₊₁ - aₙ = n. Telescoping: a₁₀₀ = a₁ + (a₂-a₁) + ... + (a₁₀₀-a₉₉) = 1 + 1 + 2 + ... + 99 = 1 + 99(100)/2 = 4951."
        }
    ]
    
    with open(data_dir / "problems.json", "w") as f:
        json.dump(sample_problems, f, indent=2)
    
    print("✓ Prepared AIME sample data")

def prepare_mmlu_pro():
    """Prepare MMLU-Pro dataset samples"""
    data_dir = Path("data/mmlu_pro")
    data_dir.mkdir(parents=True, exist_ok=True)
    
    # MMLU-Pro covers multiple subjects with more challenging questions
    sample_questions = [
        {
            "id": "mmlu_pro_001",
            "question": "In the context of distributed systems, which consistency model provides the strongest guarantees?",
            "options": "A) Eventual consistency\nB) Sequential consistency\nC) Linearizability\nD) Causal consistency",
            "answer": "C",
            "subject": "computer_science"
        },
        {
            "id": "mmlu_pro_002",
            "question": "According to the Modigliani-Miller theorem, in a perfect market with no taxes, the value of a firm is:",
            "options": "A) Dependent on its capital structure\nB) Independent of its capital structure\nC) Maximized with 100% equity financing\nD) Maximized with 100% debt financing",
            "answer": "B",
            "subject": "economics"
        },
        {
            "id": "mmlu_pro_003",
            "question": "Which philosophical position holds that mental states are identical to brain states?",
            "options": "A) Substance dualism\nB) Property dualism\nC) Functionalism\nD) Type identity theory",
            "answer": "D",
            "subject": "philosophy"
        }
    ]
    
    with open(data_dir / "questions.json", "w") as f:
        json.dump(sample_questions, f, indent=2)
    
    print("✓ Prepared MMLU-Pro sample data")

def prepare_livecode():
    """Prepare LiveCodeBench problems"""
    data_dir = Path("data/livecodebench")
    data_dir.mkdir(parents=True, exist_ok=True)
    
    sample_problems = [
        {
            "id": "lcb_001",
            "problem_statement": "Given an array of integers, find the length of the longest consecutive sequence. For example, given [100, 4, 200, 1, 3, 2], the longest consecutive sequence is [1, 2, 3, 4], so return 4.",
            "answer": "def longest_consecutive(nums):\n    if not nums:\n        return 0\n    \n    num_set = set(nums)\n    longest = 0\n    \n    for num in num_set:\n        if num - 1 not in num_set:\n            current = num\n            streak = 1\n            \n            while current + 1 in num_set:\n                current += 1\n                streak += 1\n            \n            longest = max(longest, streak)\n    \n    return longest",
            "test_cases": [
                {"input": [100, 4, 200, 1, 3, 2], "expected": 4},
                {"input": [0, 3, 7, 2, 5, 8, 4, 6, 0, 1], "expected": 9}
            ]
        },
        {
            "id": "lcb_002",
            "problem_statement": "Implement a function to detect if a linked list has a cycle. Return True if there is a cycle, False otherwise.",
            "answer": "def has_cycle(head):\n    if not head or not head.next:\n        return False\n    \n    slow = head\n    fast = head.next\n    \n    while slow != fast:\n        if not fast or not fast.next:\n            return False\n        slow = slow.next\n        fast = fast.next.next\n    \n    return True",
            "test_cases": []
        }
    ]
    
    with open(data_dir / "problems.json", "w") as f:
        json.dump(sample_problems, f, indent=2)
    
    print("✓ Prepared LiveCodeBench sample data")

def prepare_swe_bench():
    """Prepare SWE-bench verified samples"""
    data_dir = Path("data/swe_bench_verified")
    data_dir.mkdir(parents=True, exist_ok=True)
    
    # SWE-bench contains real GitHub issues from popular Python repos
    sample_issues = [
        {
            "id": "django_12345",
            "repo": "django/django",
            "issue_description": "QuerySet.update() doesn't respect auto_now on DateTimeField\n\nWhen using QuerySet.update() to update model instances, fields with auto_now=True are not automatically updated to the current timestamp.",
            "answer": "The fix involves modifying the update() method to check for auto_now fields and include them in the update.",
            "difficulty": "medium"
        },
        {
            "id": "requests_6789",
            "repo": "psf/requests",
            "issue_description": "Session cookies are not properly cleared when session.cookies.clear() is called\n\nCalling session.cookies.clear() doesn't remove cookies that were set with explicit domain/path attributes.",
            "answer": "The solution requires updating the clear() method to properly iterate through all cookies regardless of their domain/path.",
            "difficulty": "easy"
        }
    ]
    
    with open(data_dir / "issues.json", "w") as f:
        json.dump(sample_issues, f, indent=2)
    
    print("✓ Prepared SWE-bench Verified sample data")

def main():
    """Download and prepare all benchmarks"""
    print("Setting up benchmark datasets...\n")
    
    # Create data directory
    Path("data").mkdir(exist_ok=True)
    
    # Prepare each benchmark
    prepare_gpqa_diamond()
    prepare_aime()
    prepare_mmlu_pro()
    prepare_livecode()
    prepare_swe_bench()
    
    print("\n✓ All benchmark data prepared!")
    print("Note: These are sample datasets for demonstration.")
    print("For full benchmarks, you would need to download from official sources.")

if __name__ == "__main__":
    main()