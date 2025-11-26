#!/usr/bin/env python3
"""
checkcif_alerts.py

CLI tool to retrieve checkCIF alert explanations from the IUCr validation page.
Fetches alert codes with their Type, Purpose, and SUMMATION information.

Usage examples:
  python checkcif_alerts.py ABSMU01
  python checkcif_alerts.py PLAT020 PLAT021 --verbose
  python checkcif_alerts.py --list-all
  python checkcif_alerts.py --search "absorption"
  python checkcif_alerts.py ABSMU01 --cache

"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional
from urllib.request import Request, urlopen
from urllib.error import URLError

# Using only stdlib - no external dependencies
# For better parsing, we could use BeautifulSoup, but let's keep it simple

IUCR_VALIDATION_URL = "https://journals.iucr.org/services/cif/datavalidation.html"
IUCR_DETAIL_BASE_URL = "https://journals.iucr.org/services/cif/checking/"
CACHE_FILE = Path.home() / ".cache" / "checkcif_alerts.json"


def fetch_validation_page(url: str = IUCR_VALIDATION_URL, timeout: int = 10) -> str:
    """Fetch the IUCr validation page HTML content."""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        req = Request(url, headers=headers)
        with urlopen(req, timeout=timeout) as response:
            data = response.read()
            # Check if the response is gzip-compressed
            if response.headers.get('Content-Encoding') == 'gzip':
                data = gzip.decompress(data)
            return data.decode('utf-8', errors='replace')
    except URLError as e:
        raise RuntimeError(f"Failed to fetch page: {e}")


def fetch_alert_detail(detail_file: str, base_url: str = IUCR_DETAIL_BASE_URL, timeout: int = 10) -> Optional[str]:
    """Fetch the detailed page for a specific alert code."""
    if not detail_file:
        return None
    
    url = base_url + detail_file
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        req = Request(url, headers=headers)
        with urlopen(req, timeout=timeout) as response:
            data = response.read()
            # Check if the response is gzip-compressed
            if response.headers.get('Content-Encoding') == 'gzip':
                data = gzip.decompress(data)
            return data.decode('utf-8', errors='replace')
    except URLError:
        return None


def extract_summation(html: str) -> Optional[str]:
    """Extract SUMMATION text from alert detail page HTML."""
    # Look for SUMMATION section in various possible formats
    patterns = [
        r'<b>SUMMATION</b>[:\s]*</?\w*>\s*(.+?)(?:</?(?:p|br|div|table|h\d)|\Z)',
        r'SUMMATION[:\s]*(?:<[^>]+>)*\s*(.+?)(?:</?(?:p|br|div|table|h\d)|\Z)',
        r'<p[^>]*>\s*SUMMATION[:\s]*(.+?)(?:</p>|\Z)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, html, re.IGNORECASE | re.DOTALL)
        if match:
            summation = match.group(1).strip()
            # Clean up HTML tags
            summation = re.sub(r'<[^>]+>', ' ', summation)
            summation = summation.replace('&nbsp;', ' ')
            summation = re.sub(r'\s+', ' ', summation).strip()
            if summation and len(summation) > 10:  # Ensure it's meaningful
                return summation
    
    return None


def parse_alert_table(html: str) -> Dict[str, Dict[str, str]]:
    """Parse the HTML table to extract alert codes, types, and purposes.
    
    Returns a dict mapping alert codes to their metadata:
    {
        'ABSMU01': {'type': '1', 'purpose': 'To check that...', 'detail_file': 'ABSMU_01.html'},
        ...
    }
    """
    alerts = {}
    
    # Parse HTML table rows: <tr><td>CODE</td><td>TYPE</td><td>PURPOSE</td></tr>
    # Extract all table rows
    tr_pattern = re.compile(r'<tr[^>]*>(.*?)</tr>', re.DOTALL | re.IGNORECASE)
    
    for tr_match in tr_pattern.finditer(html):
        row_html = tr_match.group(1)
        
        # Extract all td cells in this row
        td_pattern = re.compile(r'<td[^>]*>(.*?)</td>', re.DOTALL | re.IGNORECASE)
        cells = td_pattern.findall(row_html)
        
        if len(cells) >= 3:
            # First cell contains the alert code (might be in a link)
            code_cell = cells[0]
            
            # Extract detail file link if present
            detail_file = None
            detail_match = re.search(r'makeHelpWindow\(["\']([^"\']+)["\']', code_cell)
            if detail_match:
                detail_file = detail_match.group(1)
            
            # Extract text from potential link: <a href='...'>CODE</a> or just CODE
            code_match = re.search(r'>([A-Z]+\d+)<', code_cell)
            if not code_match:
                code_match = re.search(r'([A-Z]+\d+)', code_cell)
            
            if code_match:
                code = code_match.group(1).strip()
                alert_type = re.sub(r'<[^>]+>', '', cells[1]).strip()
                purpose = re.sub(r'<[^>]+>', '', cells[2]).strip()
                
                # Clean up HTML entities
                purpose = purpose.replace('&nbsp;', ' ')
                purpose = re.sub(r'\s+', ' ', purpose).strip()
                
                if code and purpose:
                    alerts[code] = {
                        'type': alert_type,
                        'purpose': purpose,
                        'detail_file': detail_file,
                        'summation': None  # Will be populated when detail is fetched
                    }
    
    return alerts


def find_summation_in_html(html: str, alert_code: str) -> Optional[str]:
    """Try to find SUMMATION text for a specific alert code in the HTML.
    
    The SUMMATION might be in a detailed section or linked page.
    For now, we'll look for patterns near the alert code.
    """
    # Look for patterns like "SUMMATION" or "Summary" near the alert code
    # This is a heuristic - the actual structure may vary
    
    # Try to find a section with the alert code followed by summation text
    pattern = re.compile(
        rf'{alert_code}.*?(?:SUMMATION|Summary)[:\s]*(.{{50,500}}?)(?:\n\n|\|\s*[A-Z]+\d+)',
        re.IGNORECASE | re.DOTALL
    )
    
    match = pattern.search(html)
    if match:
        summation = match.group(1).strip()
        summation = re.sub(r'<[^>]+>', '', summation)
        summation = re.sub(r'\s+', ' ', summation).strip()
        return summation
    
    return None


def save_cache(alerts: Dict[str, Dict[str, str]], cache_file: Path = CACHE_FILE) -> None:
    """Save alert data to a local cache file."""
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    with open(cache_file, 'w', encoding='utf-8') as f:
        json.dump(alerts, f, indent=2)


def load_cache(cache_file: Path = CACHE_FILE) -> Optional[Dict[str, Dict[str, str]]]:
    """Load alert data from cache if it exists."""
    if cache_file.exists():
        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return None
    return None


def get_alerts(use_cache: bool = True, force_refresh: bool = False) -> Dict[str, Dict[str, str]]:
    """Get alert data, either from cache or by fetching from the web."""
    if use_cache and not force_refresh:
        cached = load_cache()
        if cached:
            return cached
    
    # Fetch from web
    html = fetch_validation_page()
    alerts = parse_alert_table(html)
    
    if use_cache:
        save_cache(alerts)
    
    return alerts


def fetch_alert_summation(code: str, alert_info: Dict[str, str], verbose: bool = False) -> Optional[str]:
    """Fetch the SUMMATION for a specific alert code by fetching its detail page."""
    detail_file = alert_info.get('detail_file')
    if not detail_file:
        return None
    
    if verbose:
        print(f"  Fetching detail page for {code}...", file=sys.stderr)
    
    detail_html = fetch_alert_detail(detail_file)
    if not detail_html:
        return None
    
    summation = extract_summation(detail_html)
    return summation


def format_alert_info(code: str, info: Dict[str, str], verbose: bool = False) -> str:
    """Format alert information for display."""
    lines = [
        f"\n{code}",
        "=" * len(code),
        f"Type:    {info['type']}",
        f"Purpose: {info['purpose']}"
    ]
    
    if info.get('summation'):
        lines.append(f"SUMMATION: {info['summation']}")
    elif verbose:
        lines.append("SUMMATION: (Not available in cached data)")
    
    # Add detail page link if available
    if info.get('detail_file'):
        detail_url = IUCR_DETAIL_BASE_URL + info['detail_file']
        lines.append(f"Detail:  {detail_url}")
    
    return '\n'.join(lines)


def search_alerts(alerts: Dict[str, Dict[str, str]], query: str) -> List[str]:
    """Search for alerts matching a query string in code or purpose."""
    query_lower = query.lower()
    matches = []
    
    for code, info in alerts.items():
        if query_lower in code.lower() or query_lower in info['purpose'].lower():
            matches.append(code)
    
    return sorted(matches)


def parse_args(argv: List[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description='Retrieve checkCIF alert explanations from IUCr validation page',
        epilog='Alert codes are case-insensitive (e.g., absmu01 or ABSMU01)'
    )
    p.add_argument('codes', nargs='*', help='Alert codes to look up (e.g., ABSMU01, PLAT020)')
    p.add_argument('--list-all', '-l', action='store_true', help='List all available alert codes')
    p.add_argument('--search', '-s', metavar='QUERY', help='Search for alerts matching query')
    p.add_argument('--verbose', '-v', action='store_true', help='Verbose output')
    p.add_argument('--no-cache', action='store_true', help='Do not use cached data')
    p.add_argument('--refresh', '-r', action='store_true', help='Force refresh from web')
    p.add_argument('--cache-info', action='store_true', help='Show cache file location')
    p.add_argument('--fetch-summation', '-f', action='store_true', 
                   help='Fetch detailed SUMMATION from individual alert pages (slower)')
    return p.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    
    # Ensure UTF-8 encoding for stdout/stderr on Windows
    if sys.platform == 'win32':
        import io
        # Use a consistent approach that works across Python versions
        try:
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
            sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
        except Exception:
            # If wrapping fails for any reason, continue with defaults
            pass
    
    args = parse_args(list(argv))
    
    if args.cache_info:
        print(f"Cache file: {CACHE_FILE}")
        if CACHE_FILE.exists():
            print(f"Cache exists: {CACHE_FILE.stat().st_size} bytes")
        else:
            print("Cache does not exist")
        return 0
    
    use_cache = not args.no_cache
    
    try:
        if args.verbose:
            if use_cache and not args.refresh:
                cached = load_cache()
                if cached:
                    print(f"Using cached data from {CACHE_FILE}")
                else:
                    print(f"No cache found, fetching from {IUCR_VALIDATION_URL}")
            else:
                print(f"Fetching from {IUCR_VALIDATION_URL}")
        
        alerts = get_alerts(use_cache=use_cache, force_refresh=args.refresh)
        
        if not alerts:
            print("Error: No alert data could be retrieved", file=sys.stderr)
            return 1
        
        if args.verbose:
            print(f"Loaded {len(alerts)} alert codes\n")
        
        if args.list_all:
            print("Available alert codes:")
            for code in sorted(alerts.keys()):
                info = alerts[code]
                print(f"  {code:12} [Type {info['type']}] {info['purpose'][:60]}...")
            return 0
        
        if args.search:
            matches = search_alerts(alerts, args.search)
            if matches:
                print(f"Found {len(matches)} alert(s) matching '{args.search}':")
                for code in matches:
                    info = alerts[code]
                    print(f"  {code:12} [Type {info['type']}] {info['purpose'][:60]}...")
            else:
                print(f"No alerts found matching '{args.search}'")
            return 0
        
        if not args.codes:
            print("Error: Please specify alert codes or use --list-all / --search", file=sys.stderr)
            print("Example: python checkcif_alerts.py ABSMU01 PLAT020", file=sys.stderr)
            return 2
        
        # Print main page link at the start
        print(f"checkCIF validation documentation: {IUCR_VALIDATION_URL}\n")
        
        # Look up specified codes
        found_any = False
        detail_links = []  # Collect detail links to print at the end
        
        for code_input in args.codes:
            code = code_input.upper()
            
            if code in alerts:
                found_any = True
                alert_info = alerts[code]
                
                # Optionally fetch summation if requested
                if args.fetch_summation and not alert_info.get('summation'):
                    summation = fetch_alert_summation(code, alert_info, verbose=args.verbose)
                    if summation:
                        alert_info['summation'] = summation
                        # Update cache with new summation
                        if use_cache:
                            alerts[code] = alert_info
                            save_cache(alerts)
                
                print(format_alert_info(code, alert_info, verbose=args.verbose))
                
                # Collect detail link if available
                if alert_info.get('detail_file'):
                    detail_links.append((code, IUCR_DETAIL_BASE_URL + alert_info['detail_file']))
            else:
                print(f"\nAlert code '{code}' not found", file=sys.stderr)
                # Try fuzzy search
                similar = [c for c in alerts.keys() if code in c or c in code]
                if similar:
                    print(f"  Did you mean: {', '.join(similar[:5])}", file=sys.stderr)
        
        # Print detail links at the end
        if detail_links:
            print("\n" + "=" * 60)
            print("Additional information:")
            for code, url in detail_links:
                print(f"  {code}: {url}")
        
        return 0 if found_any else 1
        
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted", file=sys.stderr)
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
