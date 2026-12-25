"""Training a model that recognises the touched object from labeled recordings."""

import json
from collections import defaultdict
from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone

from .models import SensorData

FINGERS = ['thumb', 'index', 'middle', 'ring', 'little']
ANGLE_FIELDS = [f'{finger}_angle' for finger in FINGERS]
PRESSURE_FIELDS = [f'{finger}_pressure' for finger in FINGERS]
EMG_FIELDS = [f'emg_{i}' for i in range(1, 9)]
SENSOR_FIELDS = ANGLE_FIELDS + PRESSURE_FIELDS + EMG_FIELDS

# Each recording is cut into overlapping windows, one window is one training example
WINDOW = timedelta(seconds=1)
STEP = timedelta(seconds=0.5)
MIN_WINDOW_SAMPLES = 5
MAX_FOLDS = 5

MODEL_DIR = settings.BASE_DIR / 'ml_models'
MODEL_FILE = MODEL_DIR / 'touch_model.joblib'
RESULT_FILE = MODEL_DIR / 'touch_model.json'


class NotEnoughData(Exception):
    pass


def window_features(rows):
    """Rows of 18 sensor values -> mean, spread, minimum and maximum of every sensor."""
    import numpy as np
    x = np.asarray(rows, dtype=float)
    return np.concatenate([x.mean(axis=0), x.std(axis=0), x.min(axis=0), x.max(axis=0)])


def split_into_windows(samples):
    """samples: [(timestamp, values), ...] of one recording, in time order."""
    if not samples:
        return []
    windows = []
    start, last = samples[0][0], samples[-1][0]
    while True:
        rows = [values for timestamp, values in samples if start <= timestamp < start + WINDOW]
        if len(rows) >= MIN_WINDOW_SAMPLES:
            windows.append(window_features(rows))
        start += STEP
        if start + WINDOW > last:
            return windows


def load_windows():
    """{object name: [windows of recording 1, windows of recording 2, ...]}"""
    samples = defaultdict(list)
    names = {}
    query = (SensorData.objects
             .filter(recording__isnull=False, recording__ended_at__lte=timezone.now())
             .order_by('recording_id', 'timestamp', 'id')
             .values_list('recording_id', 'recording__touch_object__name', 'timestamp', *SENSOR_FIELDS))
    for recording_id, name, timestamp, *values in query:
        names[recording_id] = name
        samples[recording_id].append((timestamp, values))

    data = defaultdict(list)
    for recording_id, rows in samples.items():
        windows = split_into_windows(rows)
        if windows:
            data[names[recording_id]].append(windows)
    return data


def train():
    """Train on all labeled recordings, save the model and return the test result.

    The accuracy is measured on whole recordings that the model did not see.
    Windows of one touch are almost identical, so splitting them between
    training and test would give a falsely high accuracy.
    """
    data = load_windows()
    skipped = sorted(name for name, recordings in data.items() if len(recordings) < 2)
    data = {name: recordings for name, recordings in data.items() if len(recordings) >= 2}
    if len(data) < 2:
        raise NotEnoughData('Not enough data: record at least 2 objects, each at least 2 times.')

    # Imported here because scikit-learn loads slowly and the other pages don't need it
    import joblib
    import sklearn
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import accuracy_score, confusion_matrix
    from sklearn.model_selection import PredefinedSplit, cross_val_predict

    # Every fold holds at least one whole recording of each object
    folds = min(MAX_FOLDS, min(len(recordings) for recordings in data.values()))
    x, y, fold_of = [], [], []
    for name, recordings in data.items():
        for number, windows in enumerate(recordings):
            x += windows
            y += [name] * len(windows)
            fold_of += [number % folds] * len(windows)

    model = RandomForestClassifier(n_estimators=200, class_weight='balanced', random_state=0)
    predicted = cross_val_predict(model, x, y, cv=PredefinedSplit(fold_of))
    labels = sorted(data)
    matrix = confusion_matrix(y, predicted, labels=labels)

    model.fit(x, y)

    result = {
        'trained_at': timezone.now().isoformat(),
        'accuracy': round(100 * accuracy_score(y, predicted)),
        'labels': labels,
        'rows': [
            {
                'name': name,
                'recordings': len(data[name]),
                'counts': [int(count) for count in row],
                'correct': round(100 * int(row[i]) / int(row.sum())),
            }
            for i, (name, row) in enumerate(zip(labels, matrix))
        ],
        'recordings': sum(len(recordings) for recordings in data.values()),
        'windows': len(y),
        'skipped': skipped,
    }
    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump({'model': model, 'fields': SENSOR_FIELDS, 'sklearn': sklearn.__version__}, MODEL_FILE)
    RESULT_FILE.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result


def load_result():
    """Result of the last training, or None if the model has not been trained yet."""
    try:
        result = json.loads(RESULT_FILE.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return None
    result['trained_at'] = datetime.fromisoformat(result['trained_at'])
    return result
