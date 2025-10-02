from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .datasets_views import DatasetViewSet, DatasetCollectionViewSet

router = DefaultRouter()
router.register(r'datasets', DatasetViewSet)
router.register(r'collections', DatasetCollectionViewSet)

urlpatterns = [
    path('', include(router.urls)),
]