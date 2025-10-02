#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Analyse ONS Content for Derivable Information

Investigates what temporal, spatial, and other metadata can be extracted
from ONS dataset titles and descriptions.
"""

import json
import re
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from collections import defaultdict

def load_test_results():
    """Load the latest test results"""
    with open('scripts/testing/simplified_ons_test_results_20250924_152003.json', 'r') as f:
        return json.load(f)

def analyse_temporal_patterns(titles: List[str], descriptions: List[str]) -> Dict:
    """Analyse temporal patterns in titles and descriptions"""

    patterns = {
        'year_patterns': {
            'single_year': re.compile(r'\b(19|20)\d{2}\b'),
            'year_range': re.compile(r'\b(19|20)\d{2}[-–—]\s*(19|20)?\d{2}\b'),
            'multiple_years': re.compile(r'\b(19|20)\d{2}(?:\s*,\s*(19|20)\d{2})+\b'),
        },
        'month_patterns': {
            'month_year': re.compile(r'\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(19|20)\d{2}\b', re.IGNORECASE),
            'month_abbrev': re.compile(r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[-_\s]+(19|20)\d{2}\b', re.IGNORECASE),
        },
        'frequency_patterns': {
            'quarterly': re.compile(r'\b(quarterly|quarter|Q[1-4])\b', re.IGNORECASE),
            'annual': re.compile(r'\b(annual|yearly|year)\b', re.IGNORECASE),
            'weekly': re.compile(r'\b(weekly|week)\b', re.IGNORECASE),
            'monthly': re.compile(r'\b(monthly|month)\b', re.IGNORECASE),
        },
        'census_patterns': {
            'census_year': re.compile(r'\b(19|20)\d{2}\s+Census\b', re.IGNORECASE),
            'census_reference': re.compile(r'\bCensus\s+(19|20)\d{2}\b', re.IGNORECASE),
        }
    }

    results = defaultdict(list)
    all_text = titles + descriptions

    for text in all_text:
        if not text or text == 'N/A':
            continue

        for category, pattern_dict in patterns.items():
            for pattern_name, pattern in pattern_dict.items():
                matches = pattern.findall(text)
                if matches:
                    results[f"{category}_{pattern_name}"].extend(matches)
                    results['examples'].append({
                        'text': text[:200] + '...' if len(text) > 200 else text,
                        'pattern': pattern_name,
                        'matches': matches
                    })

    return dict(results)

def analyse_spatial_patterns(titles: List[str], descriptions: List[str]) -> Dict:
    """Analyse spatial coverage patterns"""

    patterns = {
        'countries': re.compile(r'\b(England|Wales|Scotland|Northern Ireland|United Kingdom|UK|GB|Great Britain)\b', re.IGNORECASE),
        'regions': re.compile(r'\b(North East|North West|Yorkshire|East Midlands|West Midlands|East of England|London|South East|South West)\b', re.IGNORECASE),
        'administrative': re.compile(r'\b(Local Authority|District|County|Ward|Parish|Borough|City|Council)\b', re.IGNORECASE),
        'postcodes': re.compile(r'\b(Postcode|Postal|Address|UPRN)\b', re.IGNORECASE),
        'boundaries': re.compile(r'\b(Boundary|Boundaries|Area|Areas|Geography|Geographical)\b', re.IGNORECASE),
    }

    results = defaultdict(list)
    all_text = titles + descriptions

    for text in all_text:
        if not text or text == 'N/A':
            continue

        for pattern_name, pattern in patterns.items():
            matches = pattern.findall(text)
            if matches:
                results[pattern_name].extend(matches)
                results['examples'].append({
                    'text': text[:200] + '...' if len(text) > 200 else text,
                    'pattern': pattern_name,
                    'matches': matches
                })

    return dict(results)

def analyse_format_details(titles: List[str], descriptions: List[str]) -> Dict:
    """Analyse format and file details"""

    patterns = {
        'file_formats': re.compile(r'\b(CSV|PDF|XLS|XLSX|SHP|GeoPackage|JSON|XML|ZIP)\b', re.IGNORECASE),
        'file_sizes': re.compile(r'\b(\d+(?:\.\d+)?)\s*(MB|GB|KB)\b', re.IGNORECASE),
        'service_types': re.compile(r'\b(WFS|WMS|Feature Service|Map Service|REST|API)\b', re.IGNORECASE),
        'data_types': re.compile(r'\b(Lookup|Directory|Index|Classification|Hierarchy|Statistics|Census|Survey)\b', re.IGNORECASE),
    }

    results = defaultdict(list)
    all_text = titles + descriptions

    for text in all_text:
        if not text or text == 'N/A':
            continue

        for pattern_name, pattern in patterns.items():
            matches = pattern.findall(text)
            if matches:
                results[pattern_name].extend(matches)

    return dict(results)

def analyse_contact_information(titles: List[str], descriptions: List[str]) -> Dict:
    """Analyse potential contact and attribution information"""

    patterns = {
        'organizations': re.compile(r'\b(ONS|Office for National Statistics|Ordnance Survey|Royal Mail|Gridlink|LPS)\b', re.IGNORECASE),
        'departments': re.compile(r'\b(ONS Geography|Statistics|Census|Geography)\b', re.IGNORECASE),
        'copyright': re.compile(r'\b(Copyright|Intellectual Property Rights|Crown Copyright)\b', re.IGNORECASE),
        'licensing': re.compile(r'\b(License|Licence|Terms|Conditions|Rights)\b', re.IGNORECASE),
    }

    results = defaultdict(list)
    all_text = titles + descriptions

    for text in all_text:
        if not text or text == 'N/A':
            continue

        for pattern_name, pattern in patterns.items():
            matches = pattern.findall(text)
            if matches:
                results[pattern_name].extend(matches)

    return dict(results)

def analyse_quality_indicators(titles: List[str], descriptions: List[str]) -> Dict:
    """Analyse quality and completeness indicators"""

    patterns = {
        'versions': re.compile(r'\b(version|v\d+|latest|current|updated)\b', re.IGNORECASE),
        'status': re.compile(r'\b(provisional|final|revised|preliminary|draft)\b', re.IGNORECASE),
        'currency': re.compile(r'\b(as at|current as of|updated|latest)\b', re.IGNORECASE),
        'methodology': re.compile(r'\b(methodology|method|approach|technique|calculation)\b', re.IGNORECASE),
    }

    results = defaultdict(list)
    all_text = titles + descriptions

    for text in all_text:
        if not text or text == 'N/A':
            continue

        for pattern_name, pattern in patterns.items():
            matches = pattern.findall(text)
            if matches:
                results[pattern_name].extend(matches)

    return dict(results)

def main():
    """Run comprehensive content analysis"""
    print("=" * 80)
    print("ONS CONTENT ANALYSIS FOR DERIVABLE INFORMATION")
    print("=" * 80)

    # Load test data
    test_data = load_test_results()

    # Extract all titles and descriptions
    all_titles = []
    all_descriptions = []

    for collection, data in test_data['test_results'].items():
        if data['success'] and 'sample_metadata' in data:
            for sample in data['sample_metadata']:
                all_titles.append(sample.get('title', ''))
                all_descriptions.append(sample.get('description', ''))

    print(f"Analysing {len(all_titles)} titles and {len(all_descriptions)} descriptions...")

    # Run analyses
    analyses = {
        'temporal': analyse_temporal_patterns(all_titles, all_descriptions),
        'spatial': analyse_spatial_patterns(all_titles, all_descriptions),
        'format': analyse_format_details(all_titles, all_descriptions),
        'contact': analyse_contact_information(all_titles, all_descriptions),
        'quality': analyse_quality_indicators(all_titles, all_descriptions),
    }

    # Generate report
    report = []
    report.append("ONS CONTENT ANALYSIS RESULTS")
    report.append("=" * 50)

    for analysis_type, results in analyses.items():
        report.append(f"\n{analysis_type.upper()} ANALYSIS")
        report.append("-" * 30)

        for key, values in results.items():
            if key != 'examples' and values:
                unique_values = list(set(str(v) for v in values))[:10]  # First 10 unique
                report.append(f"{key}: {len(values)} matches")
                report.append(f"  Examples: {', '.join(unique_values)}")

    # Save results
    with open('scripts/testing/ons_content_analysis.json', 'w') as f:
        json.dump(analyses, f, indent=2, default=str)

    with open('scripts/testing/ons_content_analysis_report.txt', 'w') as f:
        f.write('\n'.join(report))

    print("\n".join(report))
    print(f"\nAnalysis complete! Results saved to scripts/testing/")

    return analyses

if __name__ == "__main__":
    main()