#!/usr/bin/env python3
"""
PDF Price List Parser
Converts vendor PDF pricelists into structured JSON via OpenAI GPT-4o function-calling.
"""

import asyncio
import json
import os
import sys
from decimal import Decimal
from pathlib import Path
from typing import Dict, Any

import pdfplumber
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import ValidationError

from schema import PricedProduct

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


def convert_decimal_strings(data: Dict[str, Any]) -> Dict[str, Any]:
    """Convert string decimal values to Decimal objects for Pydantic validation."""
    if isinstance(data, dict):
        result = {}
        for key, value in data.items():
            if key in ['base_price', 'price_delta'] and value is not None:
                try:
                    result[key] = Decimal(str(value))
                except (ValueError, TypeError):
                    result[key] = None
            elif key == 'options' and isinstance(value, list):
                result[key] = []
                for option in value:
                    option_copy = option.copy()
                    if 'price_delta' in option_copy and option_copy['price_delta'] is not None:
                        try:
                            option_copy['price_delta'] = Decimal(str(option_copy['price_delta']))
                        except (ValueError, TypeError):
                            option_copy['price_delta'] = None
                    result[key].append(option_copy)
            elif key == 'computed' and isinstance(value, dict):
                computed = value.copy()
                if 'total_price' in computed and computed['total_price'] is not None:
                    try:
                        computed['total_price'] = Decimal(str(computed['total_price']))
                    except (ValueError, TypeError):
                        computed['total_price'] = None
                result[key] = computed
            else:
                result[key] = value
        return result
    return data


async def extract_pricing_with_gpt(text: str, pdf_name: str, retry_count: int = 0) -> Dict[str, Any]:
    """Extract pricing information using GPT-4o function calling."""
    prompt = USER_TEMPLATE.format(snippet=text)
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": "Return ONLY JSON that matches this schema."
                },
                {
                    "role": "user",
                    "content": prompt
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
        
        # Convert decimal strings to Decimal objects
        result = convert_decimal_strings(result)
        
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
            # Retry with error information
            error_prompt = f"""Previous attempt failed with error: {str(e)}
Please fix the JSON structure and try again. Ensure all required fields are present.
TEXT:
```{text}```"""
            
            return await extract_pricing_with_gpt(text, pdf_name, retry_count + 1)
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
    if len(sys.argv) != 2:
        print("Usage: python main.py <pdf_file>", file=sys.stderr)
        sys.exit(1)
    
    pdf_path = sys.argv[1]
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
        pricing_data = await extract_pricing_with_gpt(text, pdf_name)
        product = validate_and_compute_total(pricing_data)
        
        # Output JSON
        print(product.model_dump_json(indent=2))
        
    except Exception as e:
        print(f"Error processing PDF: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    import os
    asyncio.run(main()) 