#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Improved Temporal Coverage Extraction for ONS Data

Addresses the current issues:
1. Fixed year parsing bug (20 -> 2020)
2. Improved temporal_start/temporal_end population
3. Better inference of date ranges from context
4. Enhanced pattern recognition
"""

import re
from datetime import datetime, date
from typing import Dict, Any, Optional, List, Tuple
# from dateutil.relativedelta import relativedelta  # Not available, use timedelta instead
from datetime import timedelta

class ImprovedTemporalExtractor:
    """Improved temporal coverage extraction with better start/end date handling"""

    def __init__(self):
        self.temporal_patterns = self._init_improved_temporal_patterns()

    def _init_improved_temporal_patterns(self) -> Dict[str, re.Pattern]:
        """Initialize improved temporal extraction patterns"""
        return {
            # Fixed year patterns - capture full year
            'month_year': re.compile(r'\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\b', re.IGNORECASE),
            'month_year_abbrev': re.compile(r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[_\s-]+(\d{4})\b', re.IGNORECASE),
            'single_year': re.compile(r'\b(\d{4})\b'),

            # Enhanced year range patterns
            'year_range': re.compile(r'\b(\d{4})[-–—]\s*(\d{2,4})\b'),
            'year_to_year': re.compile(r'\b(\d{4})\s+to\s+(\d{4})\b', re.IGNORECASE),
            'between_years': re.compile(r'\bbetween\s+(\d{4})\s+and\s+(\d{4})\b', re.IGNORECASE),
            'from_year_to_year': re.compile(r'\bfrom\s+(\d{4})\s+to\s+(\d{4})\b', re.IGNORECASE),

            # Period and coverage patterns
            'covers_period': re.compile(r'\bcovers?\s+(?:the\s+)?period\s+(\d{4})[-–—]?(\d{4})?\b', re.IGNORECASE),
            'data_for_period': re.compile(r'\bdata\s+for\s+(?:the\s+)?period\s+(\d{4})[-–—]?(\d{4})?\b', re.IGNORECASE),
            'period_from_to': re.compile(r'\bperiod\s+from\s+(\d{4})\s+to\s+(\d{4})\b', re.IGNORECASE),

            # Census and survey specific
            'census_year': re.compile(r'\b(\d{4})\s+Census\b', re.IGNORECASE),
            'census_reference': re.compile(r'\bCensus\s+(\d{4})\b', re.IGNORECASE),

            # "As at" and currency patterns
            'as_at_month_year': re.compile(r'\bas\s+at\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\b', re.IGNORECASE),
            'as_at_year': re.compile(r'\bas\s+at\s+(\d{4})\b', re.IGNORECASE),
            'current_as_of': re.compile(r'\bcurrent\s+as\s+of\s+(\d{4})\b', re.IGNORECASE),

            # Frequency indicators
            'quarterly': re.compile(r'\b(quarterly|quarter|Q[1-4])\b', re.IGNORECASE),
            'annual': re.compile(r'\b(annual|annually|yearly|year)\b', re.IGNORECASE),
            'monthly': re.compile(r'\b(monthly|month)\b', re.IGNORECASE),
            'weekly': re.compile(r'\b(weekly|week)\b', re.IGNORECASE),

            # Release and update patterns
            'released_in': re.compile(r'\breleased?\s+in\s+(January|February|March|April|May|June|July|August|September|October|November|December)?\s*(\d{4})\b', re.IGNORECASE),
            'updated_in': re.compile(r'\bupdated?\s+in\s+(January|February|March|April|May|June|July|August|September|October|November|December)?\s*(\d{4})\b', re.IGNORECASE),
        }

    def extract_temporal_coverage(self, title: str, description: str) -> Dict[str, Any]:
        """
        Enhanced temporal coverage extraction with proper start/end date handling

        Args:
            title: Dataset title
            description: Dataset description

        Returns:
            Dictionary with temporal coverage including proper start/end dates
        """
        result = {
            'temporal_start': None,
            'temporal_end': None,
            'temporal_text': None,
            'update_frequency': None,
            'currency_date': None,
            'confidence': 'none',
            'extracted_from': [],
            'extraction_method': 'improved'
        }

        combined_text = f"{title or ''} {description or ''}"
        if not combined_text.strip():
            return result

        # 1. Extract explicit date ranges (highest priority)
        range_extracted = self._extract_explicit_ranges(combined_text, result)

        # 2. Extract single dates and infer ranges where appropriate
        if not range_extracted:
            self._extract_single_dates_with_inference(combined_text, result)

        # 3. Extract frequency information
        self._extract_frequency_info(combined_text, result)

        # 4. Validate and clean up results
        self._validate_and_clean_results(result)

        return result

    def _extract_explicit_ranges(self, text: str, result: Dict) -> bool:
        """Extract explicit date ranges from text"""
        range_found = False

        # Check for various range patterns
        range_patterns = [
            ('year_range', self.temporal_patterns['year_range']),
            ('year_to_year', self.temporal_patterns['year_to_year']),
            ('between_years', self.temporal_patterns['between_years']),
            ('from_year_to_year', self.temporal_patterns['from_year_to_year']),
            ('covers_period', self.temporal_patterns['covers_period']),
            ('data_for_period', self.temporal_patterns['data_for_period']),
            ('period_from_to', self.temporal_patterns['period_from_to']),
        ]

        for pattern_name, pattern in range_patterns:
            matches = pattern.findall(text)
            if matches:
                for match in matches:
                    start_year, end_year = match[0], match[1] if len(match) > 1 else None

                    try:
                        start_year_int = int(start_year)

                        # Handle abbreviated end years (e.g., 2020-24)
                        if end_year:
                            if len(end_year) == 2:
                                end_year_int = int(start_year[:2] + end_year)
                            else:
                                end_year_int = int(end_year)
                        else:
                            # Single year in range pattern - treat as whole year
                            end_year_int = start_year_int

                        # Ensure valid year range
                        if 1900 <= start_year_int <= 2100 and 1900 <= end_year_int <= 2100:
                            result['temporal_start'] = date(start_year_int, 1, 1)
                            result['temporal_end'] = date(end_year_int, 12, 31)
                            result['temporal_text'] = f"{start_year_int} to {end_year_int}" if start_year_int != end_year_int else str(start_year_int)
                            result['confidence'] = 'high'
                            result['extracted_from'].append(f"{pattern_name}: {start_year}-{end_year or start_year}")
                            range_found = True
                            break

                    except (ValueError, TypeError):
                        continue

            if range_found:
                break

        return range_found

    def _extract_single_dates_with_inference(self, text: str, result: Dict):
        """Extract single dates and infer appropriate ranges"""

        # Try month-year combinations first (highest confidence)
        month_year_matches = self.temporal_patterns['month_year'].findall(text)
        if month_year_matches:
            month, year = month_year_matches[-1]  # Use the last (most recent) match
            try:
                year_int = int(year)
                month_num = datetime.strptime(month, '%B').month

                # For "as at" dates, treat as currency date
                if 'as at' in text.lower():
                    result['currency_date'] = date(year_int, month_num, 1)
                    result['temporal_text'] = f"as at {month} {year}"
                    result['confidence'] = 'high'
                    result['extracted_from'].append(f"as at month-year: {month} {year}")
                else:
                    # For regular month-year, infer a reasonable range
                    result['temporal_start'] = date(year_int, month_num, 1)
                    # For datasets, assume coverage for the full month
                    if month_num == 12:
                        result['temporal_end'] = date(year_int, 12, 31)
                    else:
                        # Calculate last day of month
                        if month_num in [1, 3, 5, 7, 8, 10, 12]:
                            last_day = 31
                        elif month_num in [4, 6, 9, 11]:
                            last_day = 30
                        else:  # February
                            last_day = 29 if year_int % 4 == 0 and (year_int % 100 != 0 or year_int % 400 == 0) else 28
                        result['temporal_end'] = date(year_int, month_num, last_day)

                    result['temporal_text'] = f"{month} {year}"
                    result['confidence'] = 'high'
                    result['extracted_from'].append(f"month-year: {month} {year}")

                return True

            except (ValueError, TypeError):
                pass

        # Try abbreviated month-year
        month_abbrev_matches = self.temporal_patterns['month_year_abbrev'].findall(text)
        if month_abbrev_matches:
            month, year = month_abbrev_matches[-1]
            try:
                year_int = int(year)
                month_num = datetime.strptime(month, '%b').month

                result['temporal_start'] = date(year_int, month_num, 1)
                result['temporal_end'] = date(year_int, month_num, 1)  # Single month
                result['temporal_text'] = f"{month} {year}"
                result['confidence'] = 'high'
                result['extracted_from'].append(f"abbreviated month-year: {month} {year}")
                return True

            except (ValueError, TypeError):
                pass

        # Handle "as at" specific patterns
        as_at_matches = self.temporal_patterns['as_at_month_year'].findall(text)
        if as_at_matches:
            month, year = as_at_matches[0]
            try:
                year_int = int(year)
                month_num = datetime.strptime(month, '%B').month

                result['currency_date'] = date(year_int, month_num, 1)
                result['temporal_text'] = f"as at {month} {year}"
                result['confidence'] = 'high'
                result['extracted_from'].append(f"as at: {month} {year}")
                return True

            except (ValueError, TypeError):
                pass

        # Try single years and infer reasonable ranges
        year_matches = self.temporal_patterns['single_year'].findall(text)
        if year_matches:
            # Filter to reasonable years and take the most recent
            valid_years = [int(y) for y in year_matches if 1900 <= int(y) <= 2100]
            if valid_years:
                year_int = max(valid_years)  # Most recent year

                # For census data, treat as specific year
                if 'census' in text.lower():
                    result['temporal_start'] = date(year_int, 1, 1)
                    result['temporal_end'] = date(year_int, 12, 31)
                    result['temporal_text'] = f"{year_int} Census"
                    result['confidence'] = 'high'
                    result['extracted_from'].append(f"census year: {year_int}")
                else:
                    # For other data, assume full year coverage
                    result['temporal_start'] = date(year_int, 1, 1)
                    result['temporal_end'] = date(year_int, 12, 31)
                    result['temporal_text'] = str(year_int)
                    result['confidence'] = 'medium'
                    result['extracted_from'].append(f"year: {year_int}")

                return True

        return False

    def _extract_frequency_info(self, text: str, result: Dict):
        """Extract update frequency information"""
        frequency_patterns = [
            ('quarterly', self.temporal_patterns['quarterly']),
            ('annual', self.temporal_patterns['annual']),
            ('monthly', self.temporal_patterns['monthly']),
            ('weekly', self.temporal_patterns['weekly'])
        ]

        for freq_name, pattern in frequency_patterns:
            if pattern.search(text):
                result['update_frequency'] = freq_name
                result['extracted_from'].append(f"frequency: {freq_name}")
                break

    def _validate_and_clean_results(self, result: Dict):
        """Validate and clean up extraction results"""

        # Ensure start is before end
        if result['temporal_start'] and result['temporal_end']:
            if result['temporal_start'] > result['temporal_end']:
                result['temporal_start'], result['temporal_end'] = result['temporal_end'], result['temporal_start']

        # If we have a currency date but no start/end, derive them
        if result['currency_date'] and not result['temporal_start']:
            result['temporal_start'] = result['currency_date']
            result['temporal_end'] = result['currency_date']

        # Clean up confidence levels
        if result['temporal_start'] or result['temporal_end'] or result['currency_date']:
            if result['confidence'] == 'none':
                result['confidence'] = 'medium'

# Test function to demonstrate improvements
def test_improved_extraction():
    """Test the improved temporal extraction with sample ONS data"""

    extractor = ImprovedTemporalExtractor()

    test_cases = [
        "ONS UPRN Directory (February 2023)",
        "National Statistics Postcode Lookup (August 2025) User Guide",
        "Standard Area Measurements (2022) User Guide",
        "Middle layer Super Output Areas (December 2021) Boundaries EW BFE",
        "Census 2021 Data for England and Wales",
        "Data covering the period 2019-2023",
        "Statistics released in March 2024",
        "Annual survey data from 2020 to 2024",
        "Quarterly data as at November 2023"
    ]

    print("=== IMPROVED TEMPORAL EXTRACTION TEST ===")

    for i, title in enumerate(test_cases, 1):
        result = extractor.extract_temporal_coverage(title, "")

        print(f"\n{i}. Title: {title}")
        print(f"   Temporal Start: {result['temporal_start']}")
        print(f"   Temporal End: {result['temporal_end']}")
        print(f"   Currency Date: {result['currency_date']}")
        print(f"   Temporal Text: {result['temporal_text']}")
        print(f"   Confidence: {result['confidence']}")
        print(f"   Extracted From: {result['extracted_from']}")

if __name__ == "__main__":
    test_improved_extraction()