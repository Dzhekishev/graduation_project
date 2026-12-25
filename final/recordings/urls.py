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
    path('training/', training, name='training'),
    path('training/objects/add/', add_object, name='add_object'),
    path('training/recordings/start/', start_recording, name='start_recording'),
    path('training/recordings/stop/', stop_recording, name='stop_recording'),
    path('training/recordings/<int:pk>/delete/', delete_recording, name='delete_recording'),
    path('training/status/', recording_status, name='recording_status'),
    path('training/train/', train_model, name='train_model'),
]
