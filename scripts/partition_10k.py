#!/usr/bin/env python3
"""
SEC Filing Partitioner - Simplified for Repetitive Use

Extracts elements from all SEC filings using unstructured's partition_html.
Optimized for efficient batch processing with minimal output.

Usage:
    python3 partition_10k.py MSFT
    python3 partition_10k.py AAPL --output-dir processed --skip-existing
"""

import os
import sys
import argparse
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

# Custom JSON encoder to handle non-serializable objects
class CustomJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if hasattr(obj, '__dict__'):
            return str(obj)
        return super().default(obj)

def serialize_metadata(obj) -> Dict[str, Any]:
    """Convert metadata object to serializable dictionary."""
    if not hasattr(obj, 'metadata') or not obj.metadata:
        return {}
    
    serializable_metadata = {}
    metadata = obj.metadata
    for key, value in metadata.__dict__.items():
        if isinstance(value, (str, int, float, bool, list, dict)) or value is None:
            serializable_metadata[key] = value
        else:
            serializable_metadata[key] = str(value)
    return serializable_metadata

# Try to import unstructured components
try:
    from unstructured.partition.html import partition_html
    from unstructured.chunking.title import chunk_by_title
    from unstructured.documents.elements import Title, NarrativeText, Table, Header
    UNSTRUCTURED_AVAILABLE = True
except ImportError:
    print("❌ Error: unstructured package not found!")
    print("Please install it with: pip install unstructured[html]")
    UNSTRUCTURED_AVAILABLE = False
    sys.exit(1)

def find_all_sec_files(ticker: str, skip_existing: bool = False, output_dir: str = "processed_10k") -> List[Dict[str, Any]]:
    """
    Find all SEC filing files for a given ticker, optionally skipping already processed files.
    
    Args:
        ticker (str): Company ticker symbol
        skip_existing (bool): Skip files that already have processed output
        output_dir (str): Output directory to check for existing files
        
    Returns:
        List[Dict]: List of file info dictionaries
    """
    ticker = ticker.upper()
    sec_base_dir = Path("sec-edgar-filings") / ticker
    output_path = Path(output_dir) / ticker
    
    if not sec_base_dir.exists():
        print(f"❌ No SEC files found for {ticker}")
        return []
    
    all_files = []
    for root, dirs, files in os.walk(sec_base_dir):
        for file in files:
            if file == "full-submission.txt":
                file_path = Path(root) / file
                path_parts = file_path.parts
                if len(path_parts) >= 4:
                    filing_type = path_parts[-3]
                    submission_id = path_parts[-2]
                    
                    # Check if already processed
                    if skip_existing:
                        output_file = output_path / f"{filing_type}_{submission_id}_elements.json"
                        if output_file.exists():
                            continue
                    
                    file_info = {
                        'path': file_path,
                        'filing_type': filing_type,
                        'submission_id': submission_id
                    }
                    all_files.append(file_info)
    
    return all_files

def extract_html_from_sec_filing(content: str) -> str:
    """
    Extract HTML content from SEC filing format.
    
    Args:
        content (str): Raw SEC filing content
        
    Returns:
        str: Extracted HTML content
    """
    # Find the first <html> tag
    html_start = content.find('<html')
    if html_start == -1:
        return ""
    
    # Find the last </html> tag
    html_end = content.rfind('</html>')
    if html_end == -1:
        return ""
    
    # Extract HTML content
    html_content = content[html_start:html_end + 7]  # +7 for '</html>'
    
    return html_content

def partition_sec_file(file_info: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract elements from a single SEC filing using unstructured.
    
    Args:
        file_info (Dict): File info dictionary with path, filing_type, submission_id
        
    Returns:
        Dict[str, Any]: Element extraction results with metadata
    """
    file_path = file_info['path']
    filing_type = file_info['filing_type']
    submission_id = file_info['submission_id']
    
    try:
        # Read and extract HTML content
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        html_content = extract_html_from_sec_filing(content)
        if not html_content:
            return None
        
        # Partition the HTML content
        elements = partition_html(text=html_content, infer_table_structure=True, strategy='fast')
        
        # Create chunks using chunk_by_title from unstructured package
        chunks = chunk_by_title(elements, max_characters=2500, combine_text_under_n_chars=200, new_after_n_chars=1800)
        
        # Process chunks efficiently - extract element types from chunks
        element_types = {}
        chunk_data = []
        
        for i, chunk in enumerate(chunks):
            # Extract text from chunk
            chunk_text = chunk.text if hasattr(chunk, 'text') and chunk.text else ""
            
            chunk_info = {
                'chunk_id': i,
                'text': chunk_text,
                'metadata': serialize_metadata(chunk)
            }
            
            chunk_data.append(chunk_info)
            
            # Count element types from chunk metadata if available
            if hasattr(chunk, 'metadata') and chunk.metadata and hasattr(chunk.metadata, 'orig_elements'):
                for element in chunk.metadata.orig_elements:
                    element_type = type(element).__name__
                    element_types[element_type] = element_types.get(element_type, 0) + 1
        
        
        return {
            'file_path': str(file_path),
            'filing_type': filing_type,
            'submission_id': submission_id,
            'file_size_chars': len(content),
            'html_size_chars': len(html_content),
            'total_elements': sum(element_types.values()) if element_types else 0,
            'total_chunks': len(chunk_data),
            'element_types': element_types,
            'chunks': chunk_data
        }
        
    except Exception as e:
        print(f"❌ Error processing {filing_type}-{submission_id}: {e}")
        return None

def save_single_file(data: Dict, output_path: Path, index: int) -> tuple:
    """Save a single file's data to JSON."""
    if data is None:
        return None, None
    
    filing_type = data.get('filing_type', 'UNKNOWN')
    submission_id = data.get('submission_id', 'UNKNOWN')
    json_file = output_path / f"{filing_type}_{submission_id}_elements.json"
    
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False, cls=CustomJSONEncoder)
    
    return f"elements_{index}", json_file
    
def save_partitioned_data(partitioned_data: List[Dict], ticker: str, output_dir: str) -> Dict[str, Path]:
    """
    Save partitioned data efficiently using parallel I/O.
    
    Args:
        partitioned_data: List of partitioned file data
        ticker: Company ticker
        output_dir: Output directory
        
    Returns:
        Dict[str, Path]: Paths to saved files
    """
    ticker = ticker.upper()
    output_path = Path(output_dir) / ticker
    output_path.mkdir(parents=True, exist_ok=True)
    
    saved_files = {}
    
    # Save individual files in parallel
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = []
        for i, data in enumerate(partitioned_data):
            if data is not None:
                future = executor.submit(save_single_file, data, output_path, i)
                futures.append(future)
        
        # Collect results
        for future in as_completed(futures):
            file_type, file_path = future.result()
            if file_type and file_path:
                saved_files[file_type] = file_path
    
    # Save summary report
    summary = {
        'ticker': ticker,
        'total_files_processed': len([d for d in partitioned_data if d is not None]),
        'filing_type_summary': {},
        'element_summary': {},
        'processing_timestamp': str(Path().cwd()),
        'output_directory': str(output_path)
    }
    
    # Aggregate filing type and element type counts
    for data in partitioned_data:
        if data:
            filing_type = data.get('filing_type', 'UNKNOWN')
            if filing_type not in summary['filing_type_summary']:
                summary['filing_type_summary'][filing_type] = {
                    'count': 0,
                    'total_elements': 0,
                    'total_chunks': 0,
                    'element_types': {}
                }
            
            summary['filing_type_summary'][filing_type]['count'] += 1
            summary['filing_type_summary'][filing_type]['total_elements'] += data.get('total_elements', 0)
            summary['filing_type_summary'][filing_type]['total_chunks'] += data.get('total_chunks', 0)
            
            # Aggregate element types by filing type
            if 'element_types' in data:
                for element_type, count in data['element_types'].items():
                    if element_type not in summary['filing_type_summary'][filing_type]['element_types']:
                        summary['filing_type_summary'][filing_type]['element_types'][element_type] = 0
                    summary['filing_type_summary'][filing_type]['element_types'][element_type] += count
                    
                    # Global element type counts
                    if element_type not in summary['element_summary']:
                        summary['element_summary'][element_type] = 0
                    summary['element_summary'][element_type] += count
    
    summary_file = output_path / f"{ticker.lower()}_all_filings_summary.json"
    with open(summary_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, cls=CustomJSONEncoder)
    
    saved_files['summary'] = summary_file
    return saved_files

def main():
    """
    Main function to orchestrate the SEC filing partitioning process.
    """
    parser = argparse.ArgumentParser(
        description="Extract elements from SEC filings using unstructured (simplified for batch processing)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 partition_10k.py MSFT
  python3 partition_10k.py AAPL --output-dir processed --skip-existing
  python3 partition_10k.py TSLA --skip-existing
        """
    )
    
    parser.add_argument(
        'ticker',
        help='Company ticker symbol (e.g., MSFT, AAPL, TSLA)'
    )
    
    parser.add_argument(
        '--output-dir',
        default='processed_10k',
        help='Output directory for processed files (default: processed_10k)'
    )
    
    parser.add_argument(
        '--skip-existing',
        action='store_true',
        help='Skip files that already have processed output'
    )
    
    parser.add_argument(
        '--workers',
        type=int,
        default=4,
        help='Number of parallel workers (default: 4)'
    )
    
    args = parser.parse_args()
    
    # Check if unstructured is available
    if not UNSTRUCTURED_AVAILABLE:
        print("❌ Error: unstructured package not found!")
        print("Please install it with: pip install unstructured[html]")
        sys.exit(1)
    
    # Find files to process
    all_files = find_all_sec_files(args.ticker, args.skip_existing, args.output_dir)
    
    if not all_files:
        print(f"❌ No files to process for {args.ticker}")
        sys.exit(1)
    
    print(f"Processing {len(all_files)} files for {args.ticker}...")
    
    # Process files in parallel
    partitioned_data = []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        # Submit all tasks
        future_to_file = {executor.submit(partition_sec_file, file_info): file_info for file_info in all_files}
        
        # Collect results as they complete
        for future in as_completed(future_to_file):
            result = future.result()
            partitioned_data.append(result)
    
    # Save results
    saved_files = save_partitioned_data(partitioned_data, args.ticker, args.output_dir)
    
    # Summary
    successful_files = len([d for d in partitioned_data if d is not None])
    total_elements = sum(d.get('total_elements', 0) for d in partitioned_data if d)
    total_chunks = sum(d.get('total_chunks', 0) for d in partitioned_data if d)
    
    print(f"✅ Processed {successful_files}/{len(all_files)} files, {total_elements} elements, {total_chunks} chunks extracted")

if __name__ == "__main__":
    main()
