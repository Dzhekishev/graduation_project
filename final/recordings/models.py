from django.db import models
from django.utils import timezone


class TouchObject(models.Model):
    """What the hand touches: the label the model learns to recognise."""
    name = models.CharField(max_length=60, unique=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.name


class Recording(models.Model):
    """One touch. Sensor data received between started_at and ended_at gets its label."""
    touch_object = models.ForeignKey(TouchObject, on_delete=models.PROTECT, related_name='recordings')
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField()

    class Meta:
        ordering = ['-id']

    def __str__(self):
        return f"{self.touch_object} #{self.pk}"

    @classmethod
    def unfinished(cls):
        """The recording that is counting down or running now, or None."""
        return cls.objects.filter(ended_at__gt=timezone.now()).first()

    @classmethod
    def running(cls):
        """The recording that new sensor data belongs to, or None."""
        now = timezone.now()
        return cls.objects.filter(started_at__lte=now, ended_at__gt=now).first()


class SensorData(models.Model):
    # Finger angles (flex sensors)
    thumb_angle = models.FloatField(verbose_name='Thumb angle', default=0)
    index_angle = models.FloatField(verbose_name='Index finger angle', default=0)
    middle_angle = models.FloatField(verbose_name='Middle finger angle', default=0)
    ring_angle = models.FloatField(verbose_name='Ring finger angle', default=0)
    little_angle = models.FloatField(verbose_name='Little finger angle', default=0)

    # Finger pressure (FSR sensors)
    thumb_pressure = models.FloatField(verbose_name='Thumb pressure', default=0)
    index_pressure = models.FloatField(verbose_name='Index finger pressure', default=0)
    middle_pressure = models.FloatField(verbose_name='Middle finger pressure', default=0)
    ring_pressure = models.FloatField(verbose_name='Ring finger pressure', default=0)
    little_pressure = models.FloatField(verbose_name='Little finger pressure', default=0)

    # EMG signal (Myo armband, 8 channels)
    emg_1 = models.FloatField(verbose_name='EMG channel 1', default=0)
    emg_2 = models.FloatField(verbose_name='EMG channel 2', default=0)
    emg_3 = models.FloatField(verbose_name='EMG channel 3', default=0)
    emg_4 = models.FloatField(verbose_name='EMG channel 4', default=0)
    emg_5 = models.FloatField(verbose_name='EMG channel 5', default=0)
    emg_6 = models.FloatField(verbose_name='EMG channel 6', default=0)
    emg_7 = models.FloatField(verbose_name='EMG channel 7', default=0)
    emg_8 = models.FloatField(verbose_name='EMG channel 8', default=0)

    # Labeled recording this sample belongs to (empty when nothing was being recorded)
    recording = models.ForeignKey(Recording, on_delete=models.SET_NULL, null=True, blank=True,
                                  editable=False, related_name='samples')

    # Date and time
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Sensor Data - {self.timestamp}"
