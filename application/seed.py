from application.database import db
from application.models import User, Subject, Chapter, Question
from application.seed_data import EXAMS


def seed_exams():
    """Populate the 10 starter exams once, if the DB has no subjects yet."""
    if Subject.query.first():
        return  # already seeded / admin has created content

    admin = User.query.filter_by(role="admin").first()
    admin_id = admin.id if admin else 1

    for exam in EXAMS:
        subject = Subject(
            examn_name=exam["subject"],
            description=exam.get("description", "Starter exam"),
            admin_id=admin_id,
        )
        db.session.add(subject)
        db.session.flush()

        chapter = Chapter(
            name=exam["paper"],
            description="%s level - %s minutes" % (exam["difficulty"], exam["time_limit"]),
            subject_id=subject.id,
            difficulty=exam["difficulty"],
            time_limit=exam["time_limit"],
        )
        db.session.add(chapter)
        db.session.flush()

        for q in exam["questions"]:
            text, a, b, c, d, correct, marks = q
            db.session.add(Question(
                question_text=text,
                option_a=a, option_b=b, option_c=c, option_d=d,
                correct_option=correct, marks=marks,
                chapter_id=chapter.id,
            ))

    db.session.commit()
