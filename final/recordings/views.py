from datetime import timedelta

from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Max
from django.db.models.functions import Greatest
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from rest_framework import generics

from . import ml
from .models import Recording, SensorData, TouchObject
from .serializers import SensorDataSerializer
from rest_framework.generics import RetrieveAPIView

class SensorDataListCreate(generics.ListCreateAPIView):
    queryset = SensorData.objects.all().order_by('-timestamp')
    serializer_class = SensorDataSerializer

    def perform_create(self, serializer):
        # Label the sample if a recording is running right now
        serializer.save(recording=Recording.running())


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


# ---------- Labeled recordings and model training ----------

COUNTDOWN = 3                  # seconds to take the object in hand
DURATIONS = [5, 10, 20, 30]    # seconds


def training(request):
    recordings = Recording.objects.select_related('touch_object').annotate(
        sample_count=Count('samples'),
        max_pressure=Greatest(*[Max(f'samples__{f}') for f in ml.PRESSURE_FIELDS]),
        max_emg=Greatest(*[Max(f'samples__{f}') for f in ml.EMG_FIELDS]),
    ).order_by('-id')
    return render(request, 'sensors/training.html', {
        'objects': TouchObject.objects.annotate(recording_count=Count('recordings')).order_by('id'),
        'recordings': recordings,
        'active': Recording.unfinished(),
        'durations': DURATIONS,
        'selected_object': request.session.get('touch_object'),
        'selected_duration': request.session.get('duration', 10),
        'result': ml.load_result(),
    })


@require_POST
def add_object(request):
    name = ' '.join(request.POST.get('name', '').split())[:60]
    if not name:
        messages.error(request, 'Enter the object name.')
    elif TouchObject.objects.filter(name__iexact=name).exists():
        messages.error(request, f'"{name}" is already in the list.')
    else:
        request.session['touch_object'] = TouchObject.objects.create(name=name).pk
    return redirect('training')


@require_POST
def start_recording(request):
    try:
        touch_object = TouchObject.objects.get(pk=int(request.POST.get('touch_object', '')))
        duration = int(request.POST.get('duration', ''))
    except (ValueError, TouchObject.DoesNotExist):
        messages.error(request, 'Choose an object first.')
        return redirect('training')
    if duration not in DURATIONS:
        messages.error(request, 'Choose a duration from the list.')
        return redirect('training')

    request.session['touch_object'] = touch_object.pk
    request.session['duration'] = duration

    with transaction.atomic():
        if Recording.unfinished():
            messages.error(request, 'Another recording is still running.')
        else:
            start = timezone.now() + timedelta(seconds=COUNTDOWN)
            Recording.objects.create(touch_object=touch_object, started_at=start,
                                     ended_at=start + timedelta(seconds=duration))
    return redirect('training')


@require_POST
def stop_recording(request):
    recording = Recording.unfinished()
    if recording:
        now = timezone.now()
        if recording.started_at > now:      # stopped during the countdown
            recording.delete()
        else:
            recording.ended_at = now
            recording.save(update_fields=['ended_at'])
    return redirect('training')


@require_POST
def delete_recording(request, pk):
    # The sensor rows stay in the database, they only lose the label
    get_object_or_404(Recording, pk=pk).delete()
    return redirect('training')


def recording_status(request):
    recording = Recording.unfinished()
    if recording is None:
        return JsonResponse({'active': False})
    now = timezone.now()
    return JsonResponse({
        'active': True,
        'starts_in': max(0, (recording.started_at - now).total_seconds()),
        'ends_in': (recording.ended_at - now).total_seconds(),
        'samples': recording.samples.count(),
    })


@require_POST
def train_model(request):
    try:
        ml.train()
    except ml.NotEnoughData as error:
        messages.error(request, str(error))
    return redirect('training')
