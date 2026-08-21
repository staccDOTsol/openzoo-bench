#!/usr/bin/env python3
"""
Test script to verify API connection and cost tracking
"""

import asyncio
import os
from dotenv import load_dotenv
from benchmark_runner import APIClient

# Load environment variables
load_dotenv()

async def test_api():
    """Test API connection and verify cost field is returned"""
    client = APIClient()
    
    print(f"API URL: {client.base_url}")
    print(f"API Key: {client.api_key[:20]}...")
    
    # Test with both models
    models = ["x-ai/grok-4.6", "auto"]
    
    for model in models:
        print(f"\nTesting model: {model}")
        
        messages = [
            {"role": "user", "content": "Say 'Hello benchmark test' and nothing else."}
        ]
        
        try:
            response = await client.chat_completion(model, messages, max_tokens=50)
            
            print(f"✓ Response received")
            print(f"  Model used: {response.get('model', 'unknown')}")
            print(f"  Content: {response['choices'][0]['message']['content']}")
            print(f"  Prompt tokens: {response['usage']['prompt_tokens']}")
            print(f"  Completion tokens: {response['usage']['completion_tokens']}")
            print(f"  Total tokens: {response['usage']['total_tokens']}")
            print(f"  Cost: ${response['usage'].get('cost', 0.0):.6f}")
            print(f"  Response time: {response['response_time']:.2f}s")
            
            # Check if cost field exists
            if 'cost' in response['usage']:
                print("✓ Cost field is present in usage")
            else:
                print("✗ Warning: Cost field not found in usage")
                
        except Exception as e:
            print(f"✗ Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_api())