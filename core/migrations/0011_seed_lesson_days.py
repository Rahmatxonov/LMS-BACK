from django.db import migrations


LESSON_DAYS = (
    ('Dushanba', 0),
    ('Seshanba', 1),
    ('Chorshanba', 2),
    ('Payshanba', 3),
    ('Juma', 4),
    ('Shanba', 5),
    ('Yakshanba', 6),
)


def seed_lesson_days(apps, schema_editor):
    LessonDay = apps.get_model('core', 'LessonDay')
    for name, weekday in LESSON_DAYS:
        LessonDay.objects.update_or_create(weekday=weekday, defaults={'name': name})


def remove_lesson_days(apps, schema_editor):
    LessonDay = apps.get_model('core', 'LessonDay')
    LessonDay.objects.filter(weekday__in=[weekday for _, weekday in LESSON_DAYS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0010_lessonday_group_lesson_days'),
    ]

    operations = [
        migrations.RunPython(seed_lesson_days, remove_lesson_days),
    ]
