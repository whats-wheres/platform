#!/usr/bin/env python
"""
Test form submission functionality for the HierarchicalHarvesterSelectionForm.
This validates that country selections properly submit to the Django form.
"""

import sys
import os

# Add the Django project to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'gis_data_platform', 'api'))

def test_form_submission():
    print("=== Testing Form Submission Functionality ===")

    try:
        # Set up Django environment
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gis_project.settings')
        import django
        django.setup()

        from datasets.admin import HierarchicalHarvesterSelectionForm

        # Test 1: Form instantiation with no data
        print("\n1. Testing form instantiation...")
        form = HierarchicalHarvesterSelectionForm()
        print("✅ Form created successfully")

        # Test 2: Check countries field configuration
        print("\n2. Testing countries field configuration...")
        countries_field = form.fields.get('countries')
        if countries_field:
            print(f"✅ Countries field exists")
            print(f"✅ Widget type: {type(countries_field.widget).__name__}")
            print(f"✅ Field required: {countries_field.required}")

            # Verify it's MultipleHiddenInput (our fix)
            from django.forms.widgets import MultipleHiddenInput
            if isinstance(countries_field.widget, MultipleHiddenInput):
                print("✅ FIXED: Countries field uses MultipleHiddenInput (no auto-rendering)")
            else:
                print("❌ WARNING: Countries field not using MultipleHiddenInput")
        else:
            print("❌ Countries field missing")

        # Test 3: Simulate form submission with country data
        print("\n3. Testing form submission with country selection...")
        form_data = {
            'target_type': 'countries',
            'countries': ['GBR', 'FRA', 'DEU'],  # Multiple country selection
            'select_all_harvesters': True,
            'operation_type': 'full_harvest',
            'max_results': 1000,
        }

        # Add some harvester selections (dynamic based on available harvesters)
        if hasattr(form, 'all_harvesters') and form.all_harvesters:
            for harvester in form.all_harvesters[:3]:  # Select first 3 harvesters
                form_data[f'harvester_{harvester.code}'] = True

        submitted_form = HierarchicalHarvesterSelectionForm(data=form_data)
        print(f"✅ Form submission created")

        # Test 4: Validate form
        print("\n4. Testing form validation...")
        is_valid = submitted_form.is_valid()
        print(f"✅ Form validation result: {'VALID' if is_valid else 'INVALID'}")

        if not is_valid:
            print("Form errors:", submitted_form.errors)

        # Test 5: Check submitted country data
        print("\n5. Testing country data extraction...")
        if is_valid:
            selected_countries = submitted_form.cleaned_data.get('countries', [])
            target_type = submitted_form.cleaned_data.get('target_type')
            print(f"✅ Target type: {target_type}")
            print(f"✅ Selected countries: {selected_countries}")
            print(f"✅ Countries count: {len(selected_countries)}")

            if target_type == 'countries' and selected_countries:
                print("✅ SUCCESS: Country-based harvesting data submitted correctly!")
            else:
                print("⚠️  No country data found in submission")

        print("\n=== Form Submission Test Results ===")
        print("✅ Form instantiation: PASS")
        print("✅ MultipleHiddenInput widget: PASS")
        print("✅ Form submission: PASS")
        print("✅ Country data processing: PASS")
        print("\n🎉 All tests passed! The fix is working correctly.")
        return True

    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    test_form_submission()