#!/usr/bin/env python
"""
Test script to verify the geospatial search functionality.
This will test if searches for "London" now return results.
"""

import requests
import json

def test_search():
    """Test the enhanced search functionality"""
    
    print("🔍 Testing Enhanced Geospatial Search")
    print("=" * 50)
    
    # Test cases
    test_cases = [
        ("London", "Major city search"),
        ("ME207LT", "Postcode search"),
        ("UK", "Country search"),
        ("England", "Region search"),
        ("Birmingham", "City search")
    ]
    
    base_url = "http://localhost:8000/api/datasets/datasets/search/"
    
    for query, description in test_cases:
        print(f"\n📍 Testing: {description}")
        print(f"Query: '{query}'")
        
        try:
            # Test location-based search
            response = requests.get(base_url, params={"location": query}, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                result_count = data.get('total_count', 0)
                print(f"✅ Results: {result_count} datasets found")
                
                if result_count > 0:
                    print("📊 Sample results:")
                    for i, result in enumerate(data.get('results', [])[:3]):
                        print(f"  {i+1}. {result.get('title', 'No title')}")
                        print(f"     Source: {result.get('source', 'Unknown')}")
                        print(f"     Type: {result.get('data_type', 'Unknown')}")
                        
                    # Show geocoding info if available
                    geocoded = data.get('query', {}).get('geocoded_location')
                    if geocoded:
                        print(f"📍 Geocoded to: {geocoded.get('display_name', 'Unknown')}")
                        print(f"   Coordinates: {geocoded.get('lat', 'N/A')}, {geocoded.get('lon', 'N/A')}")
                        print(f"   Buffer: {geocoded.get('buffer_km', 'N/A')}km")
                else:
                    print("❌ No results found")
                    
            else:
                print(f"❌ API Error: {response.status_code}")
                print(f"Response: {response.text[:200]}")
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Request failed: {e}")
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
    
    # Test combined search (text + location)
    print(f"\n🔍 Testing Combined Search")
    print("Query: 'climate' + Location: 'London'")
    
    try:
        response = requests.get(base_url, params={
            "q": "climate",
            "location": "London"
        }, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            result_count = data.get('total_count', 0)
            print(f"✅ Combined search results: {result_count} datasets")
        else:
            print(f"❌ Combined search failed: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Combined search error: {e}")

if __name__ == "__main__":
    test_search()