import json
import random
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import ml
from .models import Recording, SensorData, TouchObject


class RecordingTests(TestCase):
    def setUp(self):
        self.bottle = TouchObject.objects.get(name='Empty bottle')

    def send_sample(self, **values):
        response = self.client.post(reverse('sensor'), json.dumps(values), content_type='application/json')
        self.assertEqual(response.status_code, 201)
        return SensorData.objects.latest('id')

    def make_recording(self, start, end):
        now = timezone.now()
        return Recording.objects.create(touch_object=self.bottle, started_at=now + timedelta(seconds=start),
                                        ended_at=now + timedelta(seconds=end))

    def test_sample_gets_label_only_while_recording_runs(self):
        self.assertIsNone(self.send_sample(thumb_angle=1).recording)
        finished = self.make_recording(-20, -10)
        waiting = self.make_recording(5, 15)
        self.assertIsNone(self.send_sample(thumb_angle=1).recording)
        waiting.delete()
        running = self.make_recording(-1, 10)
        self.assertEqual(self.send_sample(thumb_angle=1).recording, running)
        self.assertEqual(finished.samples.count(), 0)

    def test_collector_cannot_set_label(self):
        finished = self.make_recording(-20, -10)
        self.assertIsNone(self.send_sample(recording=finished.pk).recording)

    def test_start_twice_keeps_first(self):
        data = {'touch_object': self.bottle.pk, 'duration': 10}
        self.client.post(reverse('start_recording'), data)
        self.client.post(reverse('start_recording'), data)
        self.assertEqual(Recording.objects.count(), 1)

    def test_bad_start_requests(self):
        for data in ({}, {'touch_object': 'x', 'duration': 10}, {'touch_object': self.bottle.pk, 'duration': 9999}):
            self.assertRedirects(self.client.post(reverse('start_recording'), data), reverse('training'))
        self.assertEqual(Recording.objects.count(), 0)

    def test_stop(self):
        running = self.make_recording(-1, 10)
        self.client.post(reverse('stop_recording'))
        running.refresh_from_db()
        self.assertLessEqual(running.ended_at, timezone.now())

        self.make_recording(3, 13)      # still counting down: nothing recorded, so it is removed
        self.client.post(reverse('stop_recording'))
        self.assertEqual(Recording.objects.count(), 1)

    def test_delete_keeps_sensor_rows(self):
        running = self.make_recording(-1, 10)
        self.send_sample(thumb_angle=1)
        self.client.post(reverse('delete_recording', args=[running.pk]))
        self.assertEqual(Recording.objects.count(), 0)
        self.assertIsNone(SensorData.objects.get().recording)

    def test_newest_recording_is_first(self):
        first = self.make_recording(-40, -30)
        toy = self.make_recording(-20, -10)
        toy.touch_object = TouchObject.objects.get(name='Soft toy')
        toy.save()
        last = self.make_recording(-9, -5)
        recordings = self.client.get(reverse('training')).context['recordings']
        self.assertEqual(list(recordings), [last, toy, first])

    def test_add_object(self):
        self.client.post(reverse('add_object'), {'name': ' Мягкая  игрушка '})
        self.client.post(reverse('add_object'), {'name': 'Мягкая игрушка'})
        self.assertEqual(TouchObject.objects.filter(name='Мягкая игрушка').count(), 1)


class TrainingTests(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name)
        for name, value in (('MODEL_DIR', path), ('MODEL_FILE', path / 'm.joblib'), ('RESULT_FILE', path / 'm.json')):
            patcher = mock.patch.object(ml, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.random = random.Random(0)

    def record(self, name, pressure, seconds=5):
        """A finished recording at 20 Hz with the given average pressure."""
        start = timezone.now() - timedelta(minutes=5)
        recording = Recording.objects.create(touch_object=TouchObject.objects.get(name=name), started_at=start,
                                             ended_at=start + timedelta(seconds=seconds))
        rows = SensorData.objects.bulk_create(
            SensorData(recording=recording, thumb_pressure=self.random.gauss(pressure, 0.3))
            for _ in range(seconds * 20))
        for i, row in enumerate(rows):
            row.timestamp = start + timedelta(seconds=i / 20)     # auto_now_add ignores the given time
        SensorData.objects.bulk_update(rows, ['timestamp'])

    def test_not_enough_data(self):
        self.record('Empty bottle', 1)
        self.record('Full bottle', 8)
        response = self.client.post(reverse('train_model'), follow=True)
        self.assertContains(response, 'Not enough data')
        self.assertIsNone(ml.load_result())

    def test_learns_different_objects(self):
        for _ in range(3):
            self.record('Empty bottle', 1)
            self.record('Full bottle', 8)
        self.record('Soft toy', 4)
        response = self.client.post(reverse('train_model'), follow=True)
        self.assertEqual(response.status_code, 200)
        result = ml.load_result()
        self.assertEqual(result['accuracy'], 100)
        self.assertEqual(result['labels'], ['Empty bottle', 'Full bottle'])
        self.assertEqual(result['skipped'], ['Soft toy'])
        self.assertTrue(ml.MODEL_FILE.exists())

    def test_identical_objects_are_not_recognised(self):
        """Same signal under both labels: an honest test must stay near 50%."""
        for _ in range(5):
            level = self.random.uniform(1, 8)       # every touch is a little different
            self.record('Empty bottle', level)
            self.record('Full bottle', self.random.uniform(1, 8))
        self.assertLess(ml.train()['accuracy'], 80)
