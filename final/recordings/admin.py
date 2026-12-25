from django.contrib import admin
from recordings .models import*

# Register your models here.

admin.site.register(SensorData)
admin.site.register(TouchObject)
admin.site.register(Recording)
