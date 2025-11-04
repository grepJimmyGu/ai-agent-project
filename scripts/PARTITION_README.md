# SEC 10-K File Partitioner

This script partitions downloaded 10-K SEC filings using the `unstructured` library's `partition_html` function. It extracts structured content from SEC filings and prepares it for further processing in your AI agent pipeline.

## Features

- **HTML Extraction**: Automatically extracts HTML content from SEC filing format
- **Structured Partitioning**: Uses unstructured library to parse HTML into elements
- **Text Chunking**: Splits content into manageable chunks for processing
- **Table Extraction**: Identifies and extracts tables from filings
- **Header Detection**: Finds document headers and structure
- **JSON Output**: Saves processed data in structured JSON format
- **Multi-Company Support**: Works with any company ticker

## Requirements

```bash
pip install unstructured[html]
```

## Usage

### Basic Usage
```bash
python3 scripts/partition_10k.py MSFT
```

### Advanced Usage
```bash
# Custom output directory
python3 scripts/partition_10k.py AAPL --output-dir processed_filings

# Custom chunk size
python3 scripts/partition_10k.py TSLA --chunk-size 2000

# Combined options
python3 scripts/partition_10k.py GOOGL --output-dir data/processed --chunk-size 1500
```

### Command Line Options

- `ticker`: Company ticker symbol (required)
- `--output-dir`: Output directory for processed files (default: `processed_10k`)
- `--chunk-size`: Size of text chunks in characters (default: 1000)

## Output Structure

The script creates the following files for each company:

```
processed_10k/
└── {TICKER}/
    ├── {FILING_ID}_partitioned.json    # Complete partitioned data
    ├── {ticker}_10k_chunks.json        # Text chunks only
    └── {ticker}_10k_summary.json       # Processing summary
```

### File Contents

**Partitioned Data (`*_partitioned.json`)**:
- Complete element extraction results
- Element types and counts
- Text chunks with metadata
- Tables with metadata
- Headers with metadata
- Processing statistics

**Text Chunks (`*_10k_chunks.json`)**:
- Array of text chunks
- Each chunk includes:
  - `text`: Chunk content
  - `chunk_id`: Sequential ID
  - `start_char`: Starting character position
  - `end_char`: Ending character position
  - `source_file`: Source filing identifier

**Summary Report (`*_10k_summary.json`)**:
- Processing statistics
- File counts and sizes
- Element counts by type
- Processing timestamp

## Example Results

### Microsoft (MSFT) Processing
```
📊 Processing Summary:
   Files processed: 1/1
   Total text chunks: 110
   Total tables: 38
   Total headers: 0
```

### Apple (AAPL) Processing
```
📊 Processing Summary:
   Files processed: 1/1
   Total text chunks: 109
   Total tables: 28
   Total headers: 0
```

## Using the Processed Data

### Loading Data
```python
import json

# Load chunks
with open('processed_10k/MSFT/msft_10k_chunks.json', 'r') as f:
    chunks = json.load(f)

# Load summary
with open('processed_10k/MSFT/msft_10k_summary.json', 'r') as f:
    summary = json.load(f)
```

### Searching Content
```python
# Search for specific terms
revenue_chunks = [chunk for chunk in chunks 
                  if 'revenue' in chunk['text'].lower()]
```

### Example Usage Script
Run the example script to see how to use the processed data:

```bash
python3 scripts/example_usage.py MSFT
```

## Integration with AI Agent Pipeline

This partitioned data is ready for:

1. **Phase 1: Knowledge Core**
   - Vector embeddings generation
   - Knowledge base indexing
   - Semantic search setup

2. **Phase 2: Specialist Agents**
   - Financial analysis tools
   - Document understanding
   - Table extraction and analysis

3. **Phase 3: Reasoning Engine**
   - Context-aware retrieval
   - Multi-step reasoning
   - Evidence-based responses

## Troubleshooting

### No HTML Content Found
If you see "No HTML content found in SEC filing":
- Ensure the file is a valid SEC filing
- Check that the file contains HTML tags
- Verify the file wasn't corrupted during download

### JSON Serialization Errors
If you encounter serialization errors:
- The script handles ElementMetadata objects automatically
- Check that all required packages are installed
- Ensure sufficient disk space for output files

### Memory Issues
For very large filings:
- Reduce chunk size with `--chunk-size`
- Process files individually
- Ensure sufficient RAM (recommended: 8GB+)

## Next Steps

After partitioning, the data is ready for:

1. **Embedding Generation**: Convert chunks to vector embeddings
2. **Vector Database**: Store embeddings in Qdrant or similar
3. **RAG Integration**: Connect to your agentic RAG system
4. **Financial Analysis**: Extract insights from tables and text

## Related Scripts

- `sec_downloader.py`: Download SEC filings
- `example_usage.py`: Demonstrate data usage
- `usage_examples.sh`: Usage examples and current status
