#!/usr/bin/env python3
"""
Demo script for multi-model PDF extraction.
"""

import asyncio
import sys
from pathlib import Path

# Add the current directory to Python path
sys.path.append(str(Path(__file__).parent))

from main_multi import extract_single_model_with_gpt, extract_text_from_pdf, validate_and_compute_total
from utils import print_product_summary


async def demo_multi_model():
    """Demonstrate multi-model extraction."""
    pdf_path = "samples/sample.pdf"
    
    if not Path(pdf_path).exists():
        print(f"❌ Sample PDF not found at {pdf_path}")
        return
    
    print("🚀 Multi-Model PDF Extraction Demo")
    print("=" * 50)
    
    # Extract text from PDF
    text = extract_text_from_pdf(pdf_path)
    print(f"📄 Extracted {len(text)} characters from PDF")
    
    # Try different models
    models_to_try = ["202Di", "220i", "250i"]
    
    for model in models_to_try:
        print(f"\n🔍 Trying to extract {model}...")
        try:
            pricing_data = await extract_single_model_with_gpt(text, "sample.pdf", model)
            product = validate_and_compute_total(pricing_data)
            
            print(f"✅ Successfully extracted {model}")
            print_product_summary(product)
            print("-" * 50)
            
        except Exception as e:
            print(f"❌ Failed to extract {model}: {e}")
            print("-" * 50)


if __name__ == "__main__":
    asyncio.run(demo_multi_model()) 