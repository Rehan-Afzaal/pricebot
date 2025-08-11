#!/usr/bin/env python3
"""
Multi-Model PDF Price List Parser
Extracts multiple product lines from a single PDF with model selection.
"""

import asyncio
import argparse
import json
import os
import sys
from decimal import Decimal
from pathlib import Path
from typing import Dict, Any, List

import pdfplumber
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import ValidationError

from schema import PricedProduct
from utils import print_product_summary, generate_model_code

# Load environment variables
load_dotenv()

# Initialize OpenAI client
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    print("Error: OPENAI_API_KEY not found in environment variables", file=sys.stderr)
    print("Please create a .env file with: OPENAI_API_KEY=your_key_here", file=sys.stderr)
    sys.exit(1)

client = OpenAI(api_key=api_key)

# Function schema for GPT-4o function calling
FUNCTION_SCHEMA = {
    "name": "return_pricing",
    "description": "Extract pricing information from PDF text",
    "parameters": PricedProduct.model_json_schema()
}

# System and user prompts for GPT-4o
SYSTEM_PROMPT = "Return ONLY valid JSON that matches the given schema. No comments."
USER_TEMPLATE = """You are a price-list parser. The text below is copied from a vendor PDF.
Convert it to JSON that matches the schema exactly.

Rules:
• currency = "EUR" unless another symbol appears.
• Blank / "tba" prices → price_delta = null.
• A leading "-" means a discount (negative number).
• Sum base_price + all numeric price_delta → computed.total_price.
• If anything is missing, set null (do NOT invent).
• For lead_time_weeks, look for footnotes about approvals (C, M) that might affect delivery.
• Extract ALL product models found in the text (202Di, 220i, 250i, etc.).

TEXT:
```{snippet}```"""

MULTI_MODEL_TEMPLATE = """You are a price-list parser. The text below is copied from a vendor PDF.
Extract pricing information for ALL product models found in the text.

Rules:
• currency = "EUR" unless another symbol appears.
• Blank / "tba" prices → price_delta = null.
• A leading "-" means a discount (negative number).
• Sum base_price + all numeric price_delta → computed.total_price.
• If anything is missing, set null (do NOT invent).
• For lead_time_weeks, look for footnotes about approvals (C, M) that might affect delivery.
• Return an array of products, one for each model found (202Di, 220i, 250i, etc.).

TEXT:
```{snippet}```"""


def extract_text_from_pdf(pdf_path: str, max_pages: int = 2) -> str:
    """Extract text from the first few pages of a PDF."""
    text_parts = []
    char_count = 0
    
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page_num in range(min(max_pages, len(pdf.pages))):
                page = pdf.pages[page_num]
                page_text = page.extract_text() or ""
                
                # Limit to 4000 characters total
                remaining_chars = 4000 - char_count
                if remaining_chars <= 0:
                    break
                    
                if len(page_text) > remaining_chars:
                    page_text = page_text[:remaining_chars]
                
                text_parts.append(page_text)
                char_count += len(page_text)
                
                if char_count >= 4000:
                    break
    
    except Exception as e:
        print(f"Error reading PDF: {e}", file=sys.stderr)
        sys.exit(1)
    
    return "\n".join(text_parts)


async def extract_single_model_with_gpt(text: str, pdf_name: str, target_model: str, retry_count: int = 0) -> Dict[str, Any]:
    """Extract pricing information for a specific model using GPT-4o function calling."""
    model_specific_prompt = f"""You are a price-list parser. The text below is copied from a vendor PDF.
Extract pricing information for the {target_model} model ONLY.

Rules:
• currency = "EUR" unless another symbol appears.
• Blank / "tba" prices → price_delta = null.
• A leading "-" means a discount (negative number).
• Sum base_price + all numeric price_delta → computed.total_price.
• If anything is missing, set null (do NOT invent).
• For lead_time_weeks, look for footnotes about approvals (C, M) that might affect delivery.
• Focus ONLY on the {target_model} model.

TEXT:
```{text}```"""

    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                },
                {
                    "role": "user",
                    "content": model_specific_prompt.format(text=text[:4000])
                }
            ],
            functions=[FUNCTION_SCHEMA],
            function_call={"name": "return_pricing"}
        )
        
        # Extract function call arguments
        function_call = response.choices[0].message.function_call
        if not function_call:
            raise ValueError("No function call in response")
        
        # Parse JSON from function call arguments
        result = json.loads(function_call.arguments)
        
        # Add source information
        result['source'] = {
            "document_name": pdf_name,
            "page": 1
        }
        
        # Ensure computed field exists
        if 'computed' not in result:
            result['computed'] = {"total_price": None, "lead_time_weeks": None}
        
        return result
        
    except Exception as e:
        if retry_count < 1:
            # Retry with error information for validation failures
            try:
                repair_response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {
                            "role": "system",
                            "content": SYSTEM_PROMPT
                        },
                        {
                            "role": "assistant",
                            "content": f"The previous JSON failed validation: {str(e)}. "
                                      f"Please resend ONLY corrected JSON for {target_model}."
                        }
                    ],
                    functions=[FUNCTION_SCHEMA],
                    function_call={"name": "return_pricing"}
                )
                
                repair_function_call = repair_response.choices[0].message.function_call
                if repair_function_call:
                    result = json.loads(repair_function_call.arguments)
                    result['source'] = {
                        "document_name": pdf_name,
                        "page": 1
                    }
                    # Ensure computed field exists
                    if 'computed' not in result:
                        result['computed'] = {"total_price": None, "lead_time_weeks": None}
                    return result
            except Exception as repair_error:
                print(f"Repair attempt failed: {repair_error}", file=sys.stderr)
            
            raise e
        else:
            raise e


async def extract_all_models_with_gpt(text: str, pdf_name: str, retry_count: int = 0) -> List[Dict[str, Any]]:
    """Extract pricing information for ALL models using GPT-4o function calling."""
    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": "Return ONLY valid JSON array that matches the given schema. No comments."
                },
                {
                    "role": "user",
                    "content": MULTI_MODEL_TEMPLATE.format(snippet=text[:4000])
                }
            ],
            functions=[{
                "name": "return_pricing",
                "description": "Extract pricing information for all models from PDF text",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "products": {
                            "type": "array",
                            "items": PricedProduct.model_json_schema()
                        }
                    },
                    "required": ["products"]
                }
            }],
            function_call={"name": "return_pricing"}
        )
        
        # Extract function call arguments
        function_call = response.choices[0].message.function_call
        if not function_call:
            raise ValueError("No function call in response")
        
        # Parse JSON from function call arguments
        result = json.loads(function_call.arguments)
        products = result.get('products', [])
        
        # Add source information to each product
        for product in products:
            product['source'] = {
                "document_name": pdf_name,
                "page": 1
            }
            # Ensure computed field exists
            if 'computed' not in product:
                product['computed'] = {"total_price": None, "lead_time_weeks": None}
        
        return products
        
    except Exception as e:
        if retry_count < 1:
            print(f"Multi-model extraction failed, trying single model extraction: {e}", file=sys.stderr)
            # Fallback to single model extraction
            return []
        else:
            raise e


def validate_and_compute_total(data: Dict[str, Any]) -> PricedProduct:
    """Validate data with Pydantic and compute total price."""
    try:
        # Create PricedProduct instance
        product = PricedProduct(**data)
        
        # Compute total price
        total_price = Decimal('0')
        if product.base_price:
            total_price += product.base_price
        
        for option in product.options:
            if option.price_delta:
                total_price += option.price_delta
        
        # Update computed total
        product.computed['total_price'] = total_price
        
        return product
        
    except ValidationError as e:
        print(f"Validation error: {e}", file=sys.stderr)
        raise


async def main():
    """Main function to process PDF and output JSON."""
    parser = argparse.ArgumentParser(description='Extract pricing from PDF pricelist')
    parser.add_argument('pdf_file', help='Path to PDF file')
    parser.add_argument('--model', help='Specific model to extract (e.g., 202Di, 220i, 250i)')
    parser.add_argument('--all', action='store_true', help='Extract all models found in PDF')
    parser.add_argument('--summary', action='store_true', help='Print human-readable summary')
    
    args = parser.parse_args()
    
    pdf_path = args.pdf_file
    pdf_name = Path(pdf_path).name
    
    # Check if file exists
    if not Path(pdf_path).exists():
        print(f"Error: File '{pdf_path}' not found", file=sys.stderr)
        sys.exit(1)
    
    # Extract text from PDF
    text = extract_text_from_pdf(pdf_path)
    if not text.strip():
        print("Error: No text extracted from PDF", file=sys.stderr)
        sys.exit(1)
    
    # Extract pricing with GPT
    try:
        if args.model:
            # Extract specific model
            print(f"🔍 Extracting pricing for model: {args.model}")
            pricing_data = await extract_single_model_with_gpt(text, pdf_name, args.model)
            product = validate_and_compute_total(pricing_data)
            
            if args.summary:
                print_product_summary(product)
            else:
                print(product.model_dump_json(indent=2, exclude_none=True))
                
        elif args.all:
            # Extract all models
            print("🔍 Extracting pricing for all models...")
            products_data = await extract_all_models_with_gpt(text, pdf_name)
            
            if not products_data:
                print("No products found. Trying individual model extraction...")
                # Try common models
                common_models = ["202Di", "220i", "250i"]
                products = []
                
                for model in common_models:
                    try:
                        pricing_data = await extract_single_model_with_gpt(text, pdf_name, model)
                        product = validate_and_compute_total(pricing_data)
                        products.append(product)
                        print(f"✅ Found {model}")
                    except Exception as e:
                        print(f"❌ Failed to extract {model}: {e}")
                
                if products:
                    if args.summary:
                        for product in products:
                            print_product_summary(product)
                            print("-" * 50)
                    else:
                        print(json.dumps([p.model_dump(exclude_none=True) for p in products], indent=2))
                else:
                    print("No products could be extracted.")
            else:
                products = [validate_and_compute_total(data) for data in products_data]
                
                if args.summary:
                    for product in products:
                        print_product_summary(product)
                        print("-" * 50)
                else:
                    print(json.dumps([p.model_dump(exclude_none=True) for p in products], indent=2))
        else:
            # Default: extract 202Di
            print("🔍 Extracting pricing for default model: 202Di")
            pricing_data = await extract_single_model_with_gpt(text, pdf_name, "202Di")
            product = validate_and_compute_total(pricing_data)
            
            if args.summary:
                print_product_summary(product)
            else:
                print(product.model_dump_json(indent=2, exclude_none=True))
        
    except Exception as e:
        print(f"Error processing PDF: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main()) 