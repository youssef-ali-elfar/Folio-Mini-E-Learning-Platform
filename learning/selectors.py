from django.db.models import Count, IntegerField, OuterRef, Subquery
from django.db.models.functions import Coalesce

from courses.models import Lesson


def enrollment_reports(enrollments):
    """Count each syllabus separately so joining completions never multiplies rows."""
    totals = Lesson.objects.filter(course_id=OuterRef("course_id")).order_by().values("course_id")
    totals = totals.annotate(total=Count("pk")).values("total")
    return enrollments.select_related("course", "student").annotate(
        completed_count=Count("completions"),
        total_count=Coalesce(Subquery(totals, output_field=IntegerField()), 0),
    )
