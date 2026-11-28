from application.database import db


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(80), nullable=False)
    approved = db.Column(db.Boolean, nullable=False, default=False)
    last_active = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(20), nullable=True, default="active")   # active / flagged / blocked
    admin_note = db.Column(db.Text, nullable=True)                       # admin's review note

    # profile fields collected at signup
    avatar = db.Column(db.String(255), nullable=True)  # profile photo filename
    dob = db.Column(db.Date, nullable=True)            # date of birth (age derived from this)
    gender = db.Column(db.String(20), nullable=True)
    student_class = db.Column(db.String(80), nullable=True)
    institution = db.Column(db.String(120), nullable=True)
    location = db.Column(db.String(120), nullable=True)


class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    examn_name = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=False)
    admin_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    admin = db.relationship("User", backref=db.backref("exams", lazy=True))

    chapters = db.relationship("Chapter", backref="subject", cascade="all, delete", lazy=True)


class Chapter(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id", ondelete="CASCADE"), nullable=False)

    difficulty = db.Column(db.String(20), nullable=True, default="Medium")   # Easy / Medium / Hard
    time_limit = db.Column(db.Integer, nullable=True, default=20)             # minutes
    target_questions = db.Column(db.Integer, nullable=True)                   # planned number of questions
    max_attempts = db.Column(db.Integer, nullable=True)                       # None = unlimited retakes
    pass_percent = db.Column(db.Integer, nullable=True, default=80)           # passing mark (%)
    start_at = db.Column(db.DateTime, nullable=True)                          # availability window (optional)
    end_at = db.Column(db.DateTime, nullable=True)

    questions = db.relationship("Question", backref="chapter", cascade="all, delete", lazy=True)


class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question_text = db.Column(db.Text, nullable=False)

    option_a = db.Column(db.String(255), nullable=False)
    option_b = db.Column(db.String(255), nullable=False)
    option_c = db.Column(db.String(255), nullable=False)
    option_d = db.Column(db.String(255), nullable=False)

    correct_option = db.Column(db.String(1), nullable=False)
    marks = db.Column(db.Integer, nullable=False)
    explanation = db.Column(db.Text, nullable=True)   # cached AI/admin explanation

    chapter_id = db.Column(db.Integer, db.ForeignKey("chapter.id", ondelete="CASCADE"), nullable=False)


class UserAnswer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    chapter_id = db.Column(db.Integer, db.ForeignKey("chapter.id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("question.id"), nullable=False)
    selected_option = db.Column(db.String(1), nullable=True)
    is_correct = db.Column(db.Boolean, default=False)
    attempt_number = db.Column(db.Integer, nullable=False, default=1)
    time_taken = db.Column(db.Integer, nullable=True)   # seconds spent on the attempt
    attempted_at = db.Column(db.DateTime, nullable=True)  # when this attempt was submitted

    user = db.relationship("User", backref="answers")
    question = db.relationship("Question", backref="answers")


class Bookmark(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("question.id"), nullable=False)
    __table_args__ = (db.UniqueConstraint("user_id", "question_id", name="uq_user_question_bm"),)

    question = db.relationship("Question")
