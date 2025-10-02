from django.urls import path
<<<<<<< HEAD
from .views import SearchView, AutocompleteView
=======
from .search_views import SearchView, AutocompleteView, LocationOnlyAutocompleteView
>>>>>>> origin/main

urlpatterns = [
    path('', SearchView.as_view(), name='search'),
    path('autocomplete/', AutocompleteView.as_view(), name='autocomplete'),
<<<<<<< HEAD
=======
    path('locations/autocomplete/', LocationOnlyAutocompleteView.as_view(), name='locations-autocomplete'),
>>>>>>> origin/main
]
