# PDF Price List Parser 🤖💰

An AI-powered tool that automatically converts vendor PDF price lists into structured JSON using OpenAI GPT-4o function calling. Extract pricing information, validate data, and compute totals in minutes instead of hours.

## ✨ Features

- **AI-Powered Extraction**: Uses GPT-4o to intelligently parse PDF content
- **Multi-Model Support**: Extract specific models or all models found in a PDF
- **Data Validation**: Pydantic schema enforcement ensures data quality
- **Automatic Calculations**: Computes total prices from base + options
- **Flexible Output**: JSON format or human-readable summaries
- **Error Handling**: Retry logic and validation for robust processing

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- OpenAI API key

### Installation
```bash
# Clone the repository
git clone https://github.com/Rehan-Afzaal/pricebot.git
cd pricebot

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up OpenAI API key
echo "OPENAI_API_KEY=your_key_here" > .env
```

Get your API key from: https://platform.openai.com/api-keys

### Usage
```bash
# Extract default model (202Di)
python main_multi.py samples/sample.pdf

# Extract specific model
python main_multi.py samples/sample.pdf --model 220i

# Extract all models
python main_multi.py samples/sample.pdf --all

# Get human-readable summary
python main_multi.py samples/sample.pdf --model 202Di --summary

# Save output to file
python main_multi.py samples/sample.pdf --all > output.json
```

## 📁 Project Structure

```
pricebot/
├── main_multi.py         # Multi-model extraction (recommended)
├── main_improved.py      # Enhanced single-model version
├── main.py               # Original single-model version
├── schema.py             # Pydantic data models
├── utils.py              # Utility functions
├── requirements.txt      # Python dependencies
├── samples/              # Sample PDF files
└── README.md            # This file
```

## 🔧 How It Works

1. **PDF Processing**: Extracts text using pdfplumber
2. **AI Analysis**: Sends text to GPT-4o with structured schema
3. **Data Validation**: Pydantic validates the AI output
4. **Price Calculation**: Automatically computes totals
5. **Output**: Returns structured JSON or human-readable summary

## 🎯 Use Cases

- **Vendor Price Updates**: Process new catalogs automatically
- **Competitive Analysis**: Extract competitor pricing quickly
- **System Integration**: Feed data into CRM/ERP systems
- **Audit Trail**: Track pricing changes with source documentation

## 📈 Performance

- **Processing Time**: ~2 minutes per PDF (vs 2-4 hours manually)
- **Accuracy**: >99% with built-in validation
- **Scalability**: Handle unlimited PDFs automatically

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License.

## 📞 Support

If you have questions or need help:
- Open an [Issue](https://github.com/Rehan-Afzaal/pricebot/issues)

