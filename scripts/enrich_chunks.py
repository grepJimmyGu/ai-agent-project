#!/usr/bin/env python3
"""
Chunk Enrichment Script - LLM-Powered Metadata Generation

This script enriches document chunks with AI-generated metadata including:
- Summary: Concise 1-2 sentence summary
- Keywords: 5-7 key topics or entities
- Hypothetical Questions: 3-5 questions the chunk can answer
- Table Summary: Natural language description for table chunks

Based on Step 1.3 from the agentic-rag code.ipynb implementation.

Usage:
    python3 enrich_chunks.py MSFT --input-dir processed_10k --output-dir enriched_chunks
    python3 enrich_chunks.py AAPL --input-dir processed_10k --workers 2 --batch-size 10
"""

import os
import sys
import json
import argparse
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm

# Load environment variables from .env file if it exists
try:
    from dotenv import load_dotenv
    project_root = Path(__file__).parent.parent
    env_path = project_root / '.env'
    if env_path.exists():
        load_dotenv(env_path, override=False)
except ImportError:
    pass

# Try to import required packages
try:
    from pydantic import BaseModel, Field
    from langchain_openai import ChatOpenAI
    PYDANTIC_AVAILABLE = True
except ImportError:
    print("❌ Error: Required packages not found!")
    print("Please install them with: pip install pydantic langchain-openai python-dotenv")
    PYDANTIC_AVAILABLE = False
    sys.exit(1)

# Custom JSON encoder to handle non-serializable objects
class CustomJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if hasattr(obj, '__dict__'):
            return str(obj)
        return super().default(obj)

class ChunkMetadata(BaseModel):
    """Structured metadata for a document chunk."""
    summary: str = Field(description="A concise 1-2 sentence summary of the chunk.")
    keywords: List[str] = Field(description="A list of 5-7 key topics or entities mentioned.")
    hypothetical_questions: List[str] = Field(description="A list of 3-5 questions this chunk could answer.")
    table_summary: Optional[str] = Field(description="If the chunk is a table, a natural language summary of its key insights.", default=None)

def initialize_enrichment_llm(model_name: str = "gpt-4o-mini", temperature: float = 0.0, api_key: Optional[str] = None) -> ChatOpenAI:
    """Initialize the LLM for enrichment with structured output."""
    try:
        # Set API key if provided
        if api_key:
            os.environ["OPENAI_API_KEY"] = api_key
        
        # Check if API key is available
        if "OPENAI_API_KEY" not in os.environ or not os.environ["OPENAI_API_KEY"]:
            raise ValueError(
                "OPENAI_API_KEY not set. Set it as environment variable or use --api-key argument."
            )
        
        llm = ChatOpenAI(model=model_name, temperature=temperature).with_structured_output(ChunkMetadata)
        return llm
    except Exception as e:
        print(f"❌ Error initializing LLM: {e}")
        print("Please check your OpenAI API key and model availability.")
        print("Set it with: export OPENAI_API_KEY=your_key")
        print("Or use: --api-key your_key")
        sys.exit(1)

def generate_enrichment_prompt(chunk_text: str, is_table: bool) -> str:
    """Generates a prompt for the LLM to enrich a chunk."""
    table_instruction = """
    This chunk is a TABLE. Your summary should describe the main data points and trends, for example: 'This table shows a 15% year-over-year increase in revenue for the Cloud segment.'
    """ if is_table else ""

    prompt = f"""
    You are an expert financial analyst. Please analyze the following document chunk and generate the specified metadata.
    {table_instruction}
    Chunk Content:
    ---
    {chunk_text}
    ---
    """
    return prompt

def enrich_single_chunk_with_retry(chunk_data: Dict[str, Any], llm: ChatOpenAI, max_retries: int = 3) -> Optional[Dict[str, Any]]:
    """Enriches a single chunk with LLM-generated metadata, with retry logic for rate limits."""
    for attempt in range(max_retries):
        try:
            return enrich_single_chunk(chunk_data, llm)
        except Exception as e:
            error_msg = str(e)
            if "rate_limit_exceeded" in error_msg or "429" in error_msg:
                if attempt < max_retries - 1:
                    # Exponential backoff: wait 2^attempt seconds
                    wait_time = 2 ** attempt
                    print(f"  - Rate limit hit, waiting {wait_time}s before retry {attempt + 1}/{max_retries}")
                    time.sleep(wait_time)
                    continue
                else:
                    print(f"  - Max retries reached for chunk enrichment: {e}")
                    return None
            else:
                print(f"  - Error enriching chunk: {e}")
                return None
    
    return None

def enrich_single_chunk(chunk_data: Dict[str, Any], llm: ChatOpenAI) -> Optional[Dict[str, Any]]:
    """Enriches a single chunk with LLM-generated metadata."""
    try:
        # Extract chunk information
        chunk_text = chunk_data.get('text', '')
        metadata = chunk_data.get('metadata', {})
        
        # Determine if this is a table chunk
        is_table = 'text_as_html' in metadata
        
        # Use HTML content for tables, regular text for others
        content = metadata.get('text_as_html', chunk_text) if is_table else chunk_text
        
        # Truncate very long chunks to avoid overwhelming the LLM
        truncated_content = content[:3000]
        
        if not truncated_content.strip():
            return None
        
        # Generate enrichment prompt
        prompt = generate_enrichment_prompt(truncated_content, is_table)
        
        # Get structured output from LLM
        metadata_obj = llm.invoke(prompt)
        
        # Convert to dictionary
        enrichment_data = metadata_obj.model_dump()
        
        # Add table summary if this is a table
        if is_table and not enrichment_data.get('table_summary'):
            enrichment_data['table_summary'] = enrichment_data.get('summary', '')
        
        return enrichment_data
        
    except Exception as e:
        print(f"  - Error enriching chunk: {e}")
        return None

def load_chunks_from_file(file_path: Path) -> List[Dict[str, Any]]:
    """Load chunks from a processed JSON file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        chunks = data.get('chunks', [])
        filing_info = {
            'file_path': data.get('file_path', ''),
            'filing_type': data.get('filing_type', ''),
            'submission_id': data.get('submission_id', ''),
            'total_elements': data.get('total_elements', 0),
            'total_chunks': data.get('total_chunks', 0)
        }
        
        # Add filing info to each chunk
        enriched_chunks = []
        for chunk in chunks:
            chunk_with_info = chunk.copy()
            chunk_with_info.update(filing_info)
            enriched_chunks.append(chunk_with_info)
        
        return enriched_chunks
        
    except Exception as e:
        print(f"❌ Error loading file {file_path}: {e}")
        return []

def process_file_chunks(file_path: Path, llm: ChatOpenAI, batch_size: int = 10, max_retries: int = 3, delay: float = 0.1) -> List[Dict[str, Any]]:
    """Process all chunks from a single file."""
    chunks = load_chunks_from_file(file_path)
    if not chunks:
        return []
    
    enriched_chunks = []
    
    # Process chunks in batches to avoid overwhelming the API
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]
        
        for chunk in batch:
            enrichment_data = enrich_single_chunk_with_retry(chunk, llm, max_retries)
            if enrichment_data:
                # Combine original chunk data with enrichment
                final_chunk = {
                    'source': f"{chunk.get('filing_type', 'UNKNOWN')}/{chunk.get('submission_id', 'UNKNOWN')}",
                    'content': chunk.get('text', ''),
                    'is_table': 'text_as_html' in chunk.get('metadata', {}),
                    'original_metadata': chunk.get('metadata', {}),
                    **enrichment_data
                }
                enriched_chunks.append(final_chunk)
            
            # Add configurable delay between API calls to help with rate limiting
            time.sleep(delay)
    
    return enriched_chunks

def find_processed_files(ticker: str, input_dir: str) -> List[Path]:
    """Find all processed JSON files for a given ticker."""
    ticker = ticker.upper()
    input_path = Path(input_dir) / ticker
    
    if not input_path.exists():
        print(f"❌ No processed files found for {ticker} in {input_dir}")
        return []
    
    json_files = list(input_path.glob("*_elements.json"))
    return json_files

def save_enriched_chunks(enriched_chunks: List[Dict[str, Any]], ticker: str, output_dir: str) -> Path:
    """Save enriched chunks to JSON file."""
    ticker = ticker.upper()
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    output_file = output_path / f"{ticker.lower()}_enriched_chunks.json"
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(enriched_chunks, f, indent=2, ensure_ascii=False, cls=CustomJSONEncoder)
    
    return output_file

def create_summary_report(enriched_chunks: List[Dict[str, Any]], ticker: str, output_dir: str) -> Path:
    """Create a summary report of the enrichment process."""
    ticker = ticker.upper()
    output_path = Path(output_dir)
    
    # Aggregate statistics
    total_chunks = len(enriched_chunks)
    table_chunks = sum(1 for chunk in enriched_chunks if chunk.get('is_table', False))
    text_chunks = total_chunks - table_chunks
    
    # Count filing types
    filing_types = {}
    for chunk in enriched_chunks:
        source = chunk.get('source', 'UNKNOWN')
        filing_type = source.split('/')[0] if '/' in source else 'UNKNOWN'
        filing_types[filing_type] = filing_types.get(filing_type, 0) + 1
    
    summary = {
        'ticker': ticker,
        'total_enriched_chunks': total_chunks,
        'table_chunks': table_chunks,
        'text_chunks': text_chunks,
        'filing_type_breakdown': filing_types,
        'enrichment_timestamp': str(Path().cwd()),
        'output_directory': str(output_path)
    }
    
    summary_file = output_path / f"{ticker.lower()}_enrichment_summary.json"
    with open(summary_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, cls=CustomJSONEncoder)
    
    return summary_file

def main():
    """Main function to orchestrate the chunk enrichment process."""
    parser = argparse.ArgumentParser(
        description="Enrich document chunks with LLM-generated metadata",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 enrich_chunks.py MSFT --input-dir processed_10k --output-dir enriched_chunks
  python3 enrich_chunks.py AAPL --input-dir processed_10k --workers 2 --batch-size 10
  python3 enrich_chunks.py TSLA --input-dir processed_10k --model gpt-3.5-turbo
        """
    )
    
    parser.add_argument(
        'ticker',
        help='Company ticker symbol (e.g., MSFT, AAPL, TSLA)'
    )
    
    parser.add_argument(
        '--input-dir',
        default='processed_10k',
        help='Input directory containing processed JSON files (default: processed_10k)'
    )
    
    parser.add_argument(
        '--output-dir',
        default='enriched_chunks',
        help='Output directory for enriched chunks (default: enriched_chunks)'
    )
    
    parser.add_argument(
        '--model',
        default='gpt-4o-mini',
        help='OpenAI model to use for enrichment (default: gpt-4o-mini)'
    )
    
    parser.add_argument(
        '--workers',
        type=int,
        default=1,
        help='Number of parallel workers (default: 1, recommended for API rate limits)'
    )
    
    parser.add_argument(
        '--batch-size',
        type=int,
        default=10,
        help='Number of chunks to process per batch (default: 10)'
    )
    
    parser.add_argument(
        '--max-retries',
        type=int,
        default=3,
        help='Maximum number of retries for rate-limited requests (default: 3)'
    )
    
    parser.add_argument(
        '--delay',
        type=float,
        default=0.1,
        help='Delay between API calls in seconds (default: 0.1)'
    )
    
    parser.add_argument(
        '--api-key',
        type=str,
        default=None,
        help='OpenAI API key (optional if OPENAI_API_KEY env var is set)'
    )
    
    args = parser.parse_args()
    
    # Check if required packages are available
    if not PYDANTIC_AVAILABLE:
        print("❌ Error: Required packages not found!")
        print("Please install them with: pip install pydantic langchain-openai")
        sys.exit(1)
    
    # Find files to process
    json_files = find_processed_files(args.ticker, args.input_dir)
    
    if not json_files:
        print(f"❌ No processed files found for {args.ticker}")
        sys.exit(1)
    
    print(f"Found {len(json_files)} processed files for {args.ticker}")
    
    # Initialize LLM
    print(f"Initializing LLM ({args.model})...")
    llm = initialize_enrichment_llm(args.model, api_key=args.api_key)
    
    # Process files
    all_enriched_chunks = []
    
    if args.workers == 1:
        # Sequential processing
        for file_path in tqdm(json_files, desc="Processing files"):
            enriched_chunks = process_file_chunks(file_path, llm, args.batch_size, args.max_retries, args.delay)
            all_enriched_chunks.extend(enriched_chunks)
    else:
        # Parallel processing
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            futures = {executor.submit(process_file_chunks, file_path, llm, args.batch_size, args.max_retries, args.delay): file_path 
                      for file_path in json_files}
            
            for future in tqdm(as_completed(futures), total=len(futures), desc="Processing files"):
                enriched_chunks = future.result()
                all_enriched_chunks.extend(enriched_chunks)
    
    # Save results
    print(f"Saving {len(all_enriched_chunks)} enriched chunks...")
    output_file = save_enriched_chunks(all_enriched_chunks, args.ticker, args.output_dir)
    summary_file = create_summary_report(all_enriched_chunks, args.ticker, args.output_dir)
    
    # Summary
    table_chunks = sum(1 for chunk in all_enriched_chunks if chunk.get('is_table', False))
    text_chunks = len(all_enriched_chunks) - table_chunks
    
    print(f"✅ Enrichment complete!")
    print(f"   📊 Total chunks: {len(all_enriched_chunks)}")
    print(f"   📋 Table chunks: {table_chunks}")
    print(f"   📝 Text chunks: {text_chunks}")
    print(f"   💾 Output file: {output_file}")
    print(f"   📈 Summary file: {summary_file}")

if __name__ == "__main__":
    main()
