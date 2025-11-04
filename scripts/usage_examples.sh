#!/usr/bin/env bash
# SEC Downloader Usage Examples
# This script demonstrates different ways to use the sec_downloader.py script

echo "🚀 SEC Downloader Usage Examples"
echo "================================="
echo

echo "1. Basic usage - Download default filings (10-K, 10-Q, 8-K) for Microsoft:"
echo "   python3 scripts/sec_downloader.py MSFT"
echo

echo "2. Download only specific filing types for Apple:"
echo "   python3 scripts/sec_downloader.py AAPL --types 10-K 10-Q"
echo

echo "3. Download with custom limits for Google:"
echo "   python3 scripts/sec_downloader.py GOOGL --types 10-K 10-Q 8-K --limits 10-K:2 10-Q:8"
echo

echo "4. Download Tesla filings with more 8-K reports:"
echo "   python3 scripts/sec_downloader.py TSLA --types 10-K 8-K --limits 8-K:5"
echo

echo "5. Include proxy statements (DEF 14A):"
echo "   python3 scripts/sec_downloader.py NVDA --include-proxy"
echo

echo "6. Get help and see all options:"
echo "   python3 scripts/sec_downloader.py --help"
echo

echo "📊 Current downloaded companies:"
ls -1 sec-edgar-filings/ 2>/dev/null | grep -v "\.DS_Store" || echo "   No companies downloaded yet"
echo

echo "📋 Summary reports available:"
ls -1 *_filings_summary.json 2>/dev/null || echo "   No summary reports found"
echo

echo "✅ Ready to download SEC filings for any company!"
