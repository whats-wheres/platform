<<<<<<< HEAD
﻿# Register your models here.
=======
from django.contrib import admin
from .models import DataSource


@admin.register(DataSource)
class DataSourceAdmin(admin.ModelAdmin):
    list_display = ['name', 'source_type', 'base_url', 'is_active', 'last_harvested']
    list_filter = ['source_type', 'is_active']
    search_fields = ['name', 'base_url']

>>>>>>> origin/main
