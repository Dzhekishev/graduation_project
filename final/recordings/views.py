from rest_framework import generics
from django.shortcuts import render
from .models import SensorData
from .serializers import SensorDataSerializer
from rest_framework.generics import RetrieveAPIView

class SensorDataListCreate(generics.ListCreateAPIView):
    queryset = SensorData.objects.all().order_by('-timestamp')
    serializer_class = SensorDataSerializer


def dashboard(request):
    return render(request, 'sensors/dashboard.html')


def finger_angles(request):
    return render(request, 'sensors/finger_angles.html')

def finger_pressure(request):
    return render(request, 'sensors/finger_pressure.html')

def emg_signals(request):
    return render(request, 'sensors/emg_signals.html')




class SensorDataLatest(RetrieveAPIView):
    serializer_class = SensorDataSerializer

    def get_object(self):
        return SensorData.objects.order_by('-id').first()