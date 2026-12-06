from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Max


@transaction.atomic
def append_lesson(course, lesson):
    last = course.lessons.aggregate(last=Max("position"))["last"] or 0
    lesson.course = course
    lesson.position = last + 1
    lesson.save()


@transaction.atomic
def reorder_lessons(course, lesson_ids, positions):
    """Validate the complete submitted syllabus before moving any row."""
    lessons = list(course.lessons.all())
    try:
        ids = [int(value) for value in lesson_ids]
        ranks = [int(value) for value in positions]
    except (ValueError, TypeError) as error:
        raise ValidationError("Lesson IDs and positions must be whole numbers.") from error

    if len(ids) != len(lessons) or set(ids) != {lesson.pk for lesson in lessons}:
        raise ValidationError("The lesson list changed or contains an invalid lesson. Review the current list.")
    if sorted(ranks) != list(range(1, len(lessons) + 1)):
        raise ValidationError("Use each position from 1 to the number of lessons exactly once.")
    if not lessons:
        return

    # Move all rows clear of the final positions before swapping unique values.
    course.lessons.update(position=F("position") + max(lesson.position for lesson in lessons))
    rank_by_id = dict(zip(ids, ranks))
    for lesson in lessons:
        lesson.position = rank_by_id[lesson.pk]
    course.lessons.bulk_update(lessons, ["position"])
