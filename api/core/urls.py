from django.urls import path
from django.http import JsonResponse
from datetime import datetime

def index(request):
    current_time = datetime.now().strftime("%I:%M:%S %p")
    current_date = datetime.now().strftime("%A, %B %d, %Y")

    data = {
        'time': current_time,
        'date': current_date,
        'message': 'Hello from the GIS Data Platform API!',
        'version': '1.0.0'
    }

    return JsonResponse(data)

urlpatterns = [
    path('', index, name='api_index'),
]
