# Load environment variables from a local .env file (keeps secrets like
# GEMINI_API_KEY out of the code and out of git). Safe no-op if absent.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from flask import Flask, render_template
from sqlalchemy import text
from application.database import db
from flask_migrate import Migrate


app = Flask(__name__)
app.config.from_object("application.config.Config")

db.init_app(app)
migrate = Migrate(app, db)


def create_quizMaster():
    from application.models import User
    user = User.query.filter_by(role='admin').first()
    if not user:
        admin = User(role='admin', username='Gaurav(admin)', email='admin@gmail.com',
                     password='admin', approved=True)
        db.session.add(admin)
        db.session.commit()

    # Public demo student so anyone can log in and try an exam.
    if not User.query.filter_by(email='priya@gmail.com').first():
        demo = User(role='User', username='Priya (demo)', email='priya@gmail.com',
                    password='priya@123', approved=True, status='active')
        db.session.add(demo)
        db.session.commit()


def ensure_user_columns():
    """Add newer profile columns to an existing SQLite 'user' table if they're
    missing, so an old gauravdatabase.db keeps working without a manual migration."""
    def cols(table):
        return {row[1] for row in db.session.execute(text("PRAGMA table_info(%s)" % table))}

    user_cols = cols("user")
    user_add = {
        "status": "ALTER TABLE user ADD COLUMN status VARCHAR(20)",
        "admin_note": "ALTER TABLE user ADD COLUMN admin_note TEXT",
        "avatar": "ALTER TABLE user ADD COLUMN avatar VARCHAR(255)",
        "dob": "ALTER TABLE user ADD COLUMN dob DATE",
        "gender": "ALTER TABLE user ADD COLUMN gender VARCHAR(20)",
        "student_class": "ALTER TABLE user ADD COLUMN student_class VARCHAR(80)",
        "institution": "ALTER TABLE user ADD COLUMN institution VARCHAR(120)",
        "location": "ALTER TABLE user ADD COLUMN location VARCHAR(120)",
    }
    chapter_cols = cols("chapter")
    chapter_add = {
        "difficulty": "ALTER TABLE chapter ADD COLUMN difficulty VARCHAR(20)",
        "time_limit": "ALTER TABLE chapter ADD COLUMN time_limit INTEGER",
        "target_questions": "ALTER TABLE chapter ADD COLUMN target_questions INTEGER",
        "max_attempts": "ALTER TABLE chapter ADD COLUMN max_attempts INTEGER",
        "pass_percent": "ALTER TABLE chapter ADD COLUMN pass_percent INTEGER",
        "start_at": "ALTER TABLE chapter ADD COLUMN start_at DATETIME",
        "end_at": "ALTER TABLE chapter ADD COLUMN end_at DATETIME",
    }
    question_cols = cols("question")
    question_add = {
        "explanation": "ALTER TABLE question ADD COLUMN explanation TEXT",
    }
    answer_cols = cols("user_answer")
    answer_add = {
        "time_taken": "ALTER TABLE user_answer ADD COLUMN time_taken INTEGER",
        "attempted_at": "ALTER TABLE user_answer ADD COLUMN attempted_at DATETIME",
    }
    changed = False
    for col, ddl in user_add.items():
        if col not in user_cols:
            db.session.execute(text(ddl)); changed = True
    for col, ddl in chapter_add.items():
        if col not in chapter_cols:
            db.session.execute(text(ddl)); changed = True
    for col, ddl in question_add.items():
        if col not in question_cols:
            db.session.execute(text(ddl)); changed = True
    for col, ddl in answer_add.items():
        if col not in answer_cols:
            db.session.execute(text(ddl)); changed = True
    if changed:
        db.session.commit()


with app.app_context():
    from application.models import *
    db.create_all()
    ensure_user_columns()
    create_quizMaster()
    from application.seed import seed_exams
    seed_exams()

from application.routes import *


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
