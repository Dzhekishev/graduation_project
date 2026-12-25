from django.db import migrations

NAMES = ['Empty bottle', 'Full bottle', 'Soft toy', 'Empty hand']


def add_objects(apps, schema_editor):
    TouchObject = apps.get_model('recordings', 'TouchObject')
    for name in NAMES:
        TouchObject.objects.get_or_create(name=name)


class Migration(migrations.Migration):

    dependencies = [
        ('recordings', '0003_touchobject_recording'),
    ]

    operations = [
        migrations.RunPython(add_objects, migrations.RunPython.noop),
    ]
