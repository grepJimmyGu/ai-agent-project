#!/usr/bin/env python3
"""
SEC Filings Downloader

This script downloads SEC filings for any company ticker including:
- 10-K (Annual Report)
- 10-Q (Quarterly Reports) 
- 8-K (Current Reports)
- DEF 14A (Proxy Statements)

Usage:
    python3 sec_downloader.py MSFT
    python3 sec_downloader.py AAPL
    python3 sec_downloader.py GOOGL

Requirements:
- sec-edgar-downloader package
- Internet connection
"""

import os
import sys
import argparse
from pathlib import Path
from sec_edgar_downloader import Downloader

def download_company_filings(ticker, filing_types=None, limits=None):
    """
    Downloads SEC filings for any company ticker.
    
    Args:
        ticker (str): Company ticker symbol (e.g., 'MSFT', 'AAPL', 'GOOGL')
        filing_types (list): List of filing types to download (default: ['10-K', '10-Q', '8-K'])
        limits (dict): Dictionary mapping filing types to download limits (default: {'10-K': 1, '10-Q': 4, '8-K': 1})
    
    Returns:
        Path: Path to the downloaded files directory
    """
    print(f"🚀 SEC Filings Downloader for {ticker.upper()}")
    print("=" * 50)
    
    # Default filing types and limits
    if filing_types is None:
        filing_types = ['10-K', '10-Q', '8-K']
    
    if limits is None:
        limits = {
            '10-K': 1,    # Most recent annual report
            '10-Q': 4,    # Last 4 quarterly reports
            '8-K': 1,     # Most recent current report
            'DEF 14A': 1  # Most recent proxy statement
        }
    
    # Initialize the downloader with company name and email (required by SEC EDGAR API)
    dl = Downloader("AI Agent Corp", "analyst@aiagent.ai")
    COMPANY_TICKER = ticker.upper()
    
    # The downloader will create its own directory structure
    # Default location is ./sec-edgar-filings/
    downloads_dir = Path("sec-edgar-filings") / COMPANY_TICKER
    
    print(f"📁 Download directory: {downloads_dir.absolute()}")
    print(f"🏢 Company: {COMPANY_TICKER}")
    print(f"📄 Filing types: {', '.join(filing_types)}")
    print()
    
    downloaded_files = []
    
    try:
        for filing_type in filing_types:
            limit = limits.get(filing_type, 1)
            
            # Get friendly name for the filing type
            friendly_names = {
                '10-K': 'Annual Report',
                '10-Q': 'Quarterly Report',
                '8-K': 'Current Report',
                'DEF 14A': 'Proxy Statement'
            }
            friendly_name = friendly_names.get(filing_type, filing_type)
            
            print(f"📄 Downloading {filing_type} filing ({friendly_name})...")
            print(f"   Limit: {limit} {'file' if limit == 1 else 'files'}")
            
            dl.get(filing_type, COMPANY_TICKER, limit=limit)
            downloaded_files.append(filing_type)
            print(f"✅ {filing_type} filing(s) downloaded successfully")
            print()
        
        print(f"🎉 All downloads complete!")
        print(f"📊 Downloaded filing types: {', '.join(downloaded_files)}")
        print(f"📁 Files saved to: {downloads_dir.absolute()}")
        
        return downloads_dir
        
    except Exception as e:
        print(f"❌ Error during download: {e}")
        return None

def verify_downloaded_files(downloads_dir):
    """
    Verifies that the downloaded files exist and lists them with details.
    """
    print(f"\n🔍 Verifying downloaded files...")
    
    all_files = []
    
    if not downloads_dir.exists():
        print(f"❌ Directory {downloads_dir} does not exist!")
        return []
    
    # Walk through the directory structure
    for root, dirs, files in os.walk(downloads_dir):
        for file in files:
            # The downloader saves files as .txt
            if file.endswith('.txt'):
                file_path = Path(root) / file
                filing_type = file_path.parent.name
                file_size = file_path.stat().st_size
                
                all_files.append({
                    'path': file_path,
                    'type': filing_type,
                    'size': file_size,
                    'filename': file
                })
    
    if not all_files:
        print("❌ No downloaded files found!")
        return []
    
    print(f"📊 Found {len(all_files)} downloaded files:")
    print("-" * 80)
    
    for i, file_info in enumerate(all_files, 1):
        size_mb = file_info['size'] / (1024 * 1024)
        print(f"{i:2d}. {file_info['type']:8s} | {size_mb:6.2f} MB | {file_info['filename']}")
        print(f"     Path: {file_info['path']}")
    
    print("-" * 80)
    total_size_mb = sum(f['size'] for f in all_files) / (1024 * 1024)
    print(f"📈 Total size: {total_size_mb:.2f} MB")
    
    return all_files

def create_summary_report(files, ticker):
    """
    Creates a summary report of the downloaded filings.
    """
    print(f"\n📋 Creating summary report...")
    
    # Group files by type
    by_type = {}
    for file_info in files:
        filing_type = file_info['type']
        if filing_type not in by_type:
            by_type[filing_type] = []
        by_type[filing_type].append(file_info)
    
    # Create summary
    summary = {
        'company_ticker': ticker.upper(),
        'total_files': len(files),
        'total_size_mb': sum(f['size'] for f in files) / (1024 * 1024),
        'by_type': {}
    }
    
    for filing_type, type_files in by_type.items():
        summary['by_type'][filing_type] = {
            'count': len(type_files),
            'total_size_mb': sum(f['size'] for f in type_files) / (1024 * 1024),
            'files': [f['filename'] for f in type_files]
        }
    
    # Save summary to JSON
    summary_file = Path(f"{ticker.lower()}_filings_summary.json")
    with open(summary_file, 'w') as f:
        import json
        json.dump(summary, f, indent=2)
    
    print(f"✅ Summary report saved: {summary_file.absolute()}")
    
    # Print summary
    print(f"\n📊 Download Summary for {ticker.upper()}:")
    print(f"   Total files: {summary['total_files']}")
    print(f"   Total size: {summary['total_size_mb']:.2f} MB")
    print(f"   Filing types:")
    for filing_type, info in summary['by_type'].items():
        print(f"     - {filing_type}: {info['count']} files ({info['total_size_mb']:.2f} MB)")
    
    return summary_file

def main():
    """
    Main function to orchestrate the SEC filings download process.
    """
    parser = argparse.ArgumentParser(
        description="Download SEC filings for any company ticker",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 sec_downloader.py MSFT
  python3 sec_downloader.py AAPL --types 10-K 10-Q
  python3 sec_downloader.py GOOGL --types 10-K 10-Q 8-K --limits 10-K:2 10-Q:8
  python3 sec_downloader.py TSLA --types 10-K 8-K --limits 8-K:5
        """
    )
    
    parser.add_argument(
        'ticker',
        help='Company ticker symbol (e.g., MSFT, AAPL, GOOGL)'
    )
    
    parser.add_argument(
        '--types',
        nargs='+',
        default=['10-K', '10-Q', '8-K'],
        help='Filing types to download (default: 10-K 10-Q 8-K)'
    )
    
    parser.add_argument(
        '--limits',
        nargs='+',
        help='Download limits for each filing type (format: TYPE:LIMIT, e.g., 10-K:2 10-Q:8)'
    )
    
    parser.add_argument(
        '--include-proxy',
        action='store_true',
        help='Include DEF 14A (Proxy Statement) in downloads'
    )
    
    args = parser.parse_args()
    
    # Process limits argument
    limits = {}
    if args.limits:
        for limit_str in args.limits:
            try:
                filing_type, limit = limit_str.split(':')
                limits[filing_type] = int(limit)
            except ValueError:
                print(f"❌ Invalid limit format: {limit_str}. Use format TYPE:LIMIT")
                sys.exit(1)
    
    # Add default limits for any filing types not specified
    default_limits = {
        '10-K': 1,    # Most recent annual report
        '10-Q': 4,    # Last 4 quarterly reports
        '8-K': 1,     # Most recent current report
        'DEF 14A': 1  # Most recent proxy statement
    }
    
    for filing_type in args.types:
        if filing_type not in limits:
            limits[filing_type] = default_limits.get(filing_type, 1)
    
    # Add proxy statement if requested
    if args.include_proxy and 'DEF 14A' not in args.types:
        args.types.append('DEF 14A')
        if 'DEF 14A' not in limits:
            limits['DEF 14A'] = 1
    
    print(f"SEC Filings Downloader for {args.ticker.upper()}")
    print("=" * 60)
    print(f"Company: {args.ticker.upper()}")
    print(f"Filing types: {', '.join(args.types)}")
    print(f"Download limits: {', '.join([f'{k}:{v}' for k, v in limits.items()])}")
    print("Required: Internet connection and sec-edgar-downloader package")
    print()
    
    # Check if sec-edgar-downloader is available
    try:
        from sec_edgar_downloader import Downloader
    except ImportError:
        print("❌ Error: sec-edgar-downloader package not found!")
        print("Please install it with: pip install sec-edgar-downloader")
        sys.exit(1)
    
    # Step 1: Download SEC filings
    downloads_dir = download_company_filings(args.ticker, args.types, limits)
    
    if downloads_dir:
        # Step 2: Verify downloaded files
        files = verify_downloaded_files(downloads_dir)
        
        if files:
            # Step 3: Create summary report
            summary_file = create_summary_report(files, args.ticker)
            
            print(f"\n🎉 Download process completed successfully!")
            print("=" * 60)
            print(f"📁 Files location: {downloads_dir.absolute()}")
            print(f"📋 Summary report: {summary_file.absolute()}")
            print(f"📊 Total files downloaded: {len(files)}")
            print(f"🏢 Company: {args.ticker.upper()}")
            print("\n✅ Ready for data processing and analysis!")
            
        else:
            print("❌ No files found to process")
            sys.exit(1)
    else:
        print("❌ Download failed")
        sys.exit(1)

if __name__ == "__main__":
    main()
