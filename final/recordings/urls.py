from django.urls import path
from .views import*
from .views import SensorDataListCreate, SensorDataLatest

urlpatterns = [
    path('sensor/', SensorDataListCreate.as_view(), name='sensor'),
    path('sensor/latest/', SensorDataLatest.as_view(), name='sensor-data-latest'),
    path('', dashboard, name='dashboard'),
    path('finger-angles/', finger_angles, name='finger_angles'),
    path('finger-pressure/', finger_pressure, name='finger_pressure'),
    path('emg-signals/', emg_signals, name='emg_signals'),
]