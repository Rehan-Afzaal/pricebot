# PDF Price List Parser

A Python tool that converts vendor PDF pricelists into structured JSON using OpenAI GPT-4o function-calling.

## Setup

1. **Install dependencies:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Test PDF extraction:**
   ```bash
   python test_pdf_extraction.py
   ```

3. **Set up OpenAI API key:**
   Create a `.env` file in the `pricebot` directory:
   ```
   OPENAI_API_KEY=your_openai_api_key_here
   ```
   Get your API key from: https://platform.openai.com/api-keys

## Usage

### Basic Usage
```bash
python main.py samples/sample.pdf
```

### Improved GPT-4o Version
```bash
python main_improved.py samples/sample.pdf
```

### Multi-Model Version (Recommended)
```bash
# Extract specific model
python main_multi.py samples/sample.pdf --model 202Di

# Extract all models found
python main_multi.py samples/sample.pdf --all

# Extract with human-readable summary
python main_multi.py samples/sample.pdf --model 220i --summary

# Default: extracts 202Di
python main_multi.py samples/sample.pdf
```

All versions output structured JSON to stdout.

### Utility Functions
```python
from utils import print_product_summary, generate_model_code

# Print human-readable summary
print_product_summary(product)

# Generate comprehensive model code
full_code = generate_model_code(product)
print(f"Full model code: {full_code}")
```

## Project Structure

```
pricebot/
├── main.py                # Original script
├── main_improved.py      # Enhanced GPT-4o version
├── main_multi.py         # Multi-model version (recommended)
├── schema.py              # Pydantic schema
├── utils.py               # Utility functions
├── requirements.txt       # Dependencies
├── test_basic.py         # Basic tests
├── test_pdf_extraction.py # PDF extraction test
├── samples/
│   └── sample.pdf        # Sample PDF file
└── README.md             # This file
```

## Features

- Extracts text from PDF using `pdfplumber`
- Uses GPT-4o function-calling for structured extraction
- Validates output with Pydantic schema
- Computes total price from base price + options
- Handles currency conversion and price formatting
- Retry logic for failed extractions

## Output Format

The tool outputs JSON matching this schema:

```json
{
  "product_series": "DMP 331i",
  "model_code": "DMP331i-4-1-1",
  "currency": "EUR",
  "base_price": "1500.00",
  "options": [
    {
      "module": "Display",
      "code": "DISP-001",
      "description": "High-resolution display",
      "price_delta": "200.00"
    }
  ],
  "computed": {
    "total_price": "1700.00",
    "lead_time_weeks": null
  },
  "source": {
    "document_name": "sample.pdf",
    "page": 1
  }
}
``` 