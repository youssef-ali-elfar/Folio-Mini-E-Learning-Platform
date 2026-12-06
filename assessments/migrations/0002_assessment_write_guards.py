"""SQLite guards also cover bulk ORM writes, which skip Model.save and clean."""
from django.db import migrations


def guard(name, event, table, condition, message):
    return migrations.RunSQL(
        f"""CREATE TRIGGER {name} BEFORE {event} ON assessments_{table}
            WHEN {condition}
            BEGIN SELECT RAISE(ABORT, '{message}'); END;""",
        reverse_sql=f"DROP TRIGGER {name}",
    )


def released_quiz(quiz_id):
    return f"EXISTS (SELECT 1 FROM assessments_quiz WHERE id = {quiz_id} AND released_at IS NOT NULL)"


def released_question(question_id):
    return f"""EXISTS (SELECT 1 FROM assessments_question q JOIN assessments_quiz quiz ON quiz.id = q.quiz_id
                       WHERE q.id = {question_id} AND quiz.released_at IS NOT NULL)"""


invalid_release = """
    NEW.released_at IS NOT NULL AND (
        NOT EXISTS (SELECT 1 FROM assessments_question WHERE quiz_id = OLD.id)
        OR EXISTS (
            SELECT q.id FROM assessments_question q LEFT JOIN assessments_choice c ON c.question_id = q.id
            WHERE q.quiz_id = OLD.id GROUP BY q.id
            HAVING TRIM(q.prompt) = '' OR COUNT(c.id) < 2 OR SUM(c.is_correct) <> 1 OR MIN(LENGTH(TRIM(c.text))) = 0
        )
    )
"""


class Migration(migrations.Migration):
    dependencies = [("assessments", "0001_initial")]

    operations = [
        guard("quiz_starts_as_draft", "INSERT", "quiz", "NEW.released_at IS NOT NULL", "Create a draft first"),
        guard("validate_quiz_release", "UPDATE OF released_at", "quiz", invalid_release, "Invalid quiz release"),
        guard("freeze_quiz", "UPDATE", "quiz", "OLD.released_at IS NOT NULL", "Released quiz is immutable"),
        guard("freeze_question_insert", "INSERT", "question", released_quiz("NEW.quiz_id"), "Quiz is released"),
        guard("freeze_question_update", "UPDATE", "question",
              released_quiz("OLD.quiz_id") + " OR " + released_quiz("NEW.quiz_id"), "Quiz is released"),
        guard("freeze_choice_insert", "INSERT", "choice", released_question("NEW.question_id"), "Quiz is released"),
        guard("freeze_choice_update", "UPDATE", "choice",
              released_question("OLD.question_id") + " OR " + released_question("NEW.question_id"), "Quiz is released"),
        guard("freeze_attempt", "UPDATE", "quizattempt", "1", "Submitted attempt is immutable"),
        guard("freeze_answer", "UPDATE", "quizanswer", "1", "Submitted answer is immutable"),
    ]
