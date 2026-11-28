import csv
import io
from datetime import datetime
from sqlalchemy import func
from app import app
from flask import redirect, render_template, request, flash, session, url_for, current_app, Response, jsonify, send_file
from application.database import db
from application.models import Chapter, Question, Subject, User, UserAnswer, Bookmark
from application.ai import generate_questions, AIError


# Index page
@app.route ('/')
def index():
    if 'user_id' in session:
        if session['user_role']=='admin':
            return redirect(url_for("admin_dashboard"))
        else:
            return redirect(url_for("user_dashboard"))
    return render_template('index.html')


# Login Page
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        if session['user_role']=='admin':
            return redirect(url_for("admin_dashboard"))
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        user = User.query.filter_by(email=email).first()

        if not user or user.password != password:
            flash('Invalid email or password', 'error')
            return render_template('login.html')


        if user and user.password == password:
            if user.email == 'admin@gmail.com':
                session['user_id'] = user.id
                session['user_role'] = user.role
                session['user_email'] = user.email
                flash('Login successful!', 'success')
                return redirect(url_for("admin_dashboard"))  

            if not user.approved:
                flash('Your account is not approved yet!', 'error')
                return render_template('login.html')

            if (user.status or 'active') == 'blocked':
                flash('Your account has been blocked. Please contact the administrator.', 'error')
                return render_template('login.html')
            
            session['user_id'] = user.id
            session['user_role'] = user.role
            session['user_email'] = user.email

            flash('Login successful!', 'success')
            return redirect(url_for("user_dashboard"))
        flash('Invalid email or password', 'danger')
        return redirect(url_for("login"))

    return render_template('login.html')

# Signup Page
@app.route('/signup', methods=['GET', 'POST'])    
def signup():
    if request.method == 'POST':
        username = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        conform_password = request.form.get('confirm_password')

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash('Email already exists', 'error')
            return render_template('signup.html')

        if password != conform_password:
            flash('Passwords do not match', 'error')
            return render_template('signup.html')
        
        dob_raw = request.form.get('dob')
        gender = request.form.get('gender')
        student_class = request.form.get('student_class')
        institution = request.form.get('institution')
        location = request.form.get('location')

        dob = None
        if dob_raw:
            try:
                dob = datetime.strptime(dob_raw, '%Y-%m-%d').date()
            except (TypeError, ValueError):
                dob = None

        user = User(username=username, email=email, password=password, role='User',
                    approved=False, dob=dob, gender=gender, student_class=student_class,
                    institution=institution, location=location)
        db.session.add(user)
        db.session.commit()
        flash('wait for admin approval!', 'warning')
    return render_template('signup.html')

# Logout Page
@app.route('/logout')
def logout():
    session.clear()
    flash('Logout successful!', 'danger')
    return redirect(url_for("index"))


@app.route("/track_progress/<int:user_id>")
def track_progress(user_id):
    current_user_id = session.get('user_id')
    current_user_role = session.get('user_role')

    if not current_user_id:
        flash("You must be logged in to view progress.", "error")
        return redirect(url_for('login'))

    if current_user_id != user_id and current_user_role != 'admin':
        flash("You are not authorized to view this progress.", "error")
        return redirect(url_for('user_dashboard'))

    user = User.query.get_or_404(user_id)

    rows = (
        db.session.query(UserAnswer, Question, Chapter, Subject)
        .join(Question, Question.id == UserAnswer.question_id)
        .join(Chapter, Chapter.id == Question.chapter_id)
        .join(Subject, Subject.id == Chapter.subject_id)
        .filter(UserAnswer.user_id == user_id)
        .all()
    )

    attempts = {}
    correct_total = 0
    wrong_total = 0
    for ua, q, ch, subj in rows:
        key = (ua.chapter_id, ua.attempt_number)
        a = attempts.setdefault(key, {
            "earned": 0, "total": 0, "subject": subj.examn_name,
            "paper": ch.name, "attempt": ua.attempt_number,
            "difficulty": ch.difficulty or "Medium", "time_taken": 0,
            "chapter_id": ch.id, "passmark": ch.pass_percent if ch.pass_percent is not None else 80,
        })
        a["total"] += q.marks or 0
        if ua.is_correct:
            a["earned"] += q.marks or 0
            correct_total += 1
        else:
            wrong_total += 1
        if (ua.time_taken or 0) > a["time_taken"]:
            a["time_taken"] = ua.time_taken or 0
    for a in attempts.values():
        a["score"] = round((a["earned"] / a["total"] * 100), 1) if a["total"] else 0.0

    for a in attempts.values():
        a["passed"] = a["score"] >= a["passmark"]
    quiz_attempts = sorted(attempts.values(), key=lambda a: (a["paper"], a["attempt"]))
    attempted_count = len(quiz_attempts)
    completed_count = sum(1 for a in quiz_attempts if a["passed"])
    total_quizzes = db.session.query(Chapter.id).count()
    pending_count = max(total_quizzes - len({k[0] for k in attempts}), 0)
    best_score = max([a["score"] for a in quiz_attempts], default=0)
    avg_score = round(sum(a["score"] for a in quiz_attempts) / attempted_count, 1) if attempted_count else 0

    # charts
    trend_labels = ["%s #%d" % (a["paper"][:18], a["attempt"]) for a in quiz_attempts]
    trend_scores = [a["score"] for a in quiz_attempts]
    by_subject = {}
    for a in quiz_attempts:
        by_subject.setdefault(a["subject"], []).append(a["score"])
    subj_labels = sorted(by_subject.keys())
    subj_scores = [round(sum(by_subject[s]) / len(by_subject[s]), 1) for s in subj_labels]

    # average by difficulty (this user)
    by_diff = {}
    for a in quiz_attempts:
        by_diff.setdefault(a["difficulty"], []).append(a["score"])
    diff_labels = [d for d in ["Easy", "Medium", "Hard"] if d in by_diff]
    diff_scores = [round(sum(by_diff[d]) / len(by_diff[d]), 1) for d in diff_labels]

    # time spent per attempt (minutes)
    time_labels = ["%s #%d" % (a["paper"][:16], a["attempt"]) for a in quiz_attempts if a["time_taken"]]
    time_values = [round(a["time_taken"] / 60, 1) for a in quiz_attempts if a["time_taken"]]

    # ---- global rank across all students (by average score) ----
    crows = (
        db.session.query(UserAnswer, Question, User)
        .join(Question, Question.id == UserAnswer.question_id)
        .join(User, User.id == UserAnswer.user_id)
        .filter(User.role == "User")
        .all()
    )
    cagg = {}
    for ua, q, usr in crows:
        k = (usr.id, ua.chapter_id, ua.attempt_number)
        d = cagg.setdefault(k, {"earned": 0, "total": 0, "uid": usr.id})
        d["total"] += q.marks or 0
        if ua.is_correct:
            d["earned"] += q.marks or 0
    peruser = {}
    for d in cagg.values():
        pct = (d["earned"] / d["total"] * 100) if d["total"] else 0
        peruser.setdefault(d["uid"], []).append(pct)
    averages = {uid: (sum(v) / len(v)) for uid, v in peruser.items()}
    ranked = sorted(averages.items(), key=lambda kv: -kv[1])
    total_students = len(ranked)
    global_rank = next((i + 1 for i, (uid, _) in enumerate(ranked) if uid == user_id), None)
    percentile = round((total_students - global_rank) / total_students * 100) if (global_rank and total_students > 1) else (100 if global_rank else 0)
    cohort_avg = round(sum(averages.values()) / total_students, 1) if total_students else 0

    return render_template(
        "track_progress.html",
        diff_labels=diff_labels, diff_scores=diff_scores,
        time_labels=time_labels, time_values=time_values,
        correct_total=correct_total, wrong_total=wrong_total,
        global_rank=global_rank, total_students=total_students,
        percentile=percentile, cohort_avg=cohort_avg,
        user=user,
        user_id=user_id,
        quiz_attempts=quiz_attempts,
        attempted_count=attempted_count,
        completed_count=completed_count,
        pending_count=pending_count,
        best_score=best_score,
        avg_score=avg_score,
        trend_labels=trend_labels,
        trend_scores=trend_scores,
        subj_labels=subj_labels,
        subj_scores=subj_scores,
    )


# User Dashboard
@app.route("/user_dashboard")
def user_dashboard():
    if 'user_id' not in session or session.get('user_role') != 'User':
        flash('You must be logged in as a user to access this page.', 'error')
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    search_query = request.args.get('search', '').strip()
    if search_query:
        like = f"%{search_query}%"
        subjects = (Subject.query
                    .outerjoin(Chapter, Chapter.subject_id == Subject.id)
                    .filter(db.or_(Subject.examn_name.ilike(like), Chapter.name.ilike(like)))
                    .distinct().all())
    else:
        subjects = Subject.query.all()
    status = {}
    for s in subjects:
        for ch in s.chapters:
            ok, msg = _availability(ch, user.id)
            used = (db.session.query(UserAnswer.attempt_number)
                    .filter_by(user_id=user.id, chapter_id=ch.id).distinct().count())
            closed = bool(ch.end_at) and datetime.now() >= ch.end_at
            status[ch.id] = {"ok": ok, "msg": msg, "used": used, "closed": closed}
    return render_template('user_dashboard.html', subjects=subjects, user=user, status=status, search_query=search_query)
    
# Admin Dashboard    
@app.route("/admin_dashboard", methods=["GET", "POST"])
def admin_dashboard():
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('You must be logged in as an admin to access this page.', 'error')
        return redirect(url_for('login'))

    search_query = request.args.get('search', '').strip()
    if search_query:
        subjects = Subject.query.filter(Subject.examn_name.ilike(f"%{search_query}%")).all()
    else:
        subjects = Subject.query.all()

    user = User.query.filter_by(role="admin").first()

    # --- overview numbers for the dashboard charts ---
    all_subjects = Subject.query.all()
    subj_labels, subj_qcounts = [], []
    diff_counts = {"Easy": 0, "Medium": 0, "Hard": 0}
    total_papers = 0
    total_questions = 0
    for s in all_subjects:
        n = 0
        for ch in s.chapters:
            total_papers += 1
            n += len(ch.questions)
            diff_counts[ch.difficulty if ch.difficulty in diff_counts else "Medium"] += 1
        subj_labels.append(s.examn_name)
        subj_qcounts.append(n)
        total_questions += n

    total_students = User.query.filter(User.role == "User").count()
    pending_users = User.query.filter_by(approved=False).filter(User.role != "admin").count()

    return render_template(
        "admin_dashboard.html", user=user, subjects=subjects, search_query=search_query,
        subj_labels=subj_labels, subj_qcounts=subj_qcounts,
        diff_labels=list(diff_counts.keys()), diff_values=list(diff_counts.values()),
        total_subjects=len(all_subjects), total_papers=total_papers,
        total_questions=total_questions, total_students=total_students,
        pending_users=pending_users,
    )


# Route to show approval page
@app.route("/approval")
def approval():
    pending_users = User.query.filter_by(approved=False).filter(User.role != "admin").all()
    approved_users = User.query.filter_by(approved=True).filter(User.role != "admin").all()
    return render_template("approval.html", pending_users=pending_users, approved_users=approved_users)


# Route to approve user
@app.route("/approve/<int:user_id>", methods=["POST"])
def approve_user(user_id):
    user = User.query.get(user_id)
    if user:
        user.approved = True
        db.session.commit()
        flash("User approved successfully!", "success")
    return redirect(url_for("approval"))

# Route to delete/reject user (Deletes all related data)
@app.route("/delete/<int:user_id>", methods=["POST"])
def delete_user(user_id):
    user = User.query.get(user_id)
    if user:
        Bookmark.query.filter_by(user_id=user_id).delete()     # clear bookmarks
        UserAnswer.query.filter_by(user_id=user_id).delete()   # clear their attempts first
        db.session.delete(user)
        db.session.commit()
        flash("User deleted successfully!", "success")
    return redirect(request.referrer or url_for("approval"))


# Route to search users in approval page
@app.route('/search_approval', methods=['GET'])
def search_approval():
    search_query = request.args.get('search', '').strip().lower()

    pending_users = User.query.filter_by(approved=False).filter(User.role != "admin").all()
    approved_users = User.query.filter_by(approved=True).filter(User.role != "admin").all()

    if search_query:
        pending_users = [user for user in pending_users if search_query in user.username.lower()]
        approved_users = [user for user in approved_users if search_query in user.username.lower()]

    return render_template("approval.html", pending_users=pending_users, approved_users=approved_users)





# Route to create a subject with the first chapter
@app.route("/create_subject", methods=["POST"])
def create_subject():
    subject_name = (request.form.get("subject_name") or "").strip()
    difficulty = request.form.get("difficulty") or "Medium"
    try:
        time_limit = int(request.form.get("time_limit") or 20)
    except ValueError:
        time_limit = 20
    try:
        num_questions = int(request.form.get("num_questions") or 0)
    except ValueError:
        num_questions = 0
    max_attempts = request.form.get("max_attempts")
    max_attempts = int(max_attempts) if (max_attempts and max_attempts.isdigit()) else None
    start_at = _parse_dt(request.form.get("start_at"))
    end_at = _parse_dt(request.form.get("end_at"))
    try:
        pass_percent = int(request.form.get("pass_percent") or 80)
    except ValueError:
        pass_percent = 80

    if not subject_name:
        flash("Subject name is required.", "error")
        return redirect(url_for("admin_dashboard"))

    admin = User.query.filter_by(role="admin").first()
    new_subject = Subject(examn_name=subject_name, description="Created by admin",
                          admin_id=admin.id if admin else 1)
    db.session.add(new_subject)
    db.session.flush()

    new_chapter = Chapter(name=subject_name, description="%s level - %s minutes" % (difficulty, time_limit),
                          subject_id=new_subject.id, difficulty=difficulty, time_limit=time_limit,
                          target_questions=num_questions or None, max_attempts=max_attempts,
                          start_at=start_at, end_at=end_at, pass_percent=pass_percent)
    db.session.add(new_chapter)
    db.session.commit()

    if num_questions:
        flash("Quiz '%s' created at %s level. Now add %d questions." % (subject_name, difficulty, num_questions), "success")
    else:
        flash("Quiz '%s' created at %s level. Now add your questions." % (subject_name, difficulty), "success")
    return redirect(url_for("add_question", chapter_id=new_chapter.id))


# Route to add a chapter to a subject
@app.route("/add_chapter/<int:subject_id>", methods=["POST"])
def add_chapter(subject_id):
    chapter_name = request.form.get("chapter_name")
    description = request.form.get("description")

    difficulty = request.form.get("difficulty") or "Medium"
    try:
        time_limit = int(request.form.get("time_limit") or 20)
    except ValueError:
        time_limit = 20

    max_attempts = request.form.get("max_attempts")
    max_attempts = int(max_attempts) if (max_attempts and max_attempts.isdigit()) else None
    start_at = _parse_dt(request.form.get("start_at"))
    end_at = _parse_dt(request.form.get("end_at"))
    try:
        pass_percent = int(request.form.get("pass_percent") or 80)
    except ValueError:
        pass_percent = 80

    if chapter_name and description:
        new_chapter = Chapter(name=chapter_name, description=description, subject_id=subject_id,
                              difficulty=difficulty, time_limit=time_limit,
                              max_attempts=max_attempts, start_at=start_at, end_at=end_at,
                              pass_percent=pass_percent)
        db.session.add(new_chapter)
        db.session.commit()
        flash("Chapter added successfully!", "success")

    return redirect(url_for("admin_dashboard"))


# Route to edit a chapter
@app.route('/edit_chapter/<int:chapter_id>', methods=['POST'])
def edit_chapter(chapter_id):
    chapter = Chapter.query.get(chapter_id)
    if chapter:
        chapter.name = request.form.get('chapter_name')
        chapter.description = request.form.get('description')
        difficulty = request.form.get('difficulty')
        if difficulty:
            chapter.difficulty = difficulty
        tl = request.form.get('time_limit')
        if tl:
            try:
                chapter.time_limit = int(tl)
            except ValueError:
                pass
        ma = request.form.get('max_attempts')
        chapter.max_attempts = int(ma) if (ma and ma.isdigit()) else None
        pp = request.form.get('pass_percent')
        if pp and pp.isdigit():
            chapter.pass_percent = int(pp)
        if 'start_at' in request.form:
            chapter.start_at = _parse_dt(request.form.get('start_at'))
        if 'end_at' in request.form:
            chapter.end_at = _parse_dt(request.form.get('end_at'))
        db.session.commit()
    return redirect(url_for('admin_dashboard')) 



# Route to delete a chapter
@app.route("/delete_chapter/<int:chapter_id>", methods=["POST"])
def delete_chapter(chapter_id):
    chapter = Chapter.query.get(chapter_id)
    if chapter:

        q_ids = [q.id for q in Question.query.filter_by(chapter_id=chapter_id).all()]
        if q_ids:
            Bookmark.query.filter(Bookmark.question_id.in_(q_ids)).delete(synchronize_session=False)
        UserAnswer.query.filter_by(chapter_id=chapter_id).delete()   # clear attempts on this paper
        Question.query.filter_by(chapter_id=chapter_id).delete()
        db.session.commit()

        subject = chapter.subject
        db.session.delete(chapter)
        db.session.commit()  

  
        remaining_chapters = Chapter.query.filter_by(subject_id=subject.id).count()
        if remaining_chapters == 0:
            db.session.delete(subject)
            db.session.commit() 

            flash("Subject deleted as the last chapter was removed!", "error")
        else:
            flash("Chapter deleted successfully!", "warning")

    return redirect(url_for("admin_dashboard"))





# Route to add a question
@app.route("/add_question/<int:chapter_id>", methods=["GET", "POST"])
def add_question(chapter_id):
    if request.method == "POST":
        question_text = request.form["question_text"]
        option_a = request.form["option_a"]
        option_b = request.form["option_b"]
        option_c = request.form["option_c"]
        option_d = request.form["option_d"]
        correct_option = request.form["correct_option"]
        marks = request.form["marks"]

        new_question = Question(
            question_text=question_text,
            option_a=option_a,
            option_b=option_b,
            option_c=option_c,
            option_d=option_d,
            correct_option=correct_option,
            marks=marks,
            chapter_id=chapter_id
        )

        db.session.add(new_question)
        db.session.commit()
        
        flash("Question added successfully!", "success")
        return redirect(url_for("add_question", chapter_id=chapter_id))

    questions = Question.query.filter_by(chapter_id=chapter_id).all()
    chapter = Chapter.query.get(chapter_id)
    return render_template("add_question.html", questions=questions, chapter_id=chapter_id, chapter=chapter)



# Route to delete a question
@app.route("/delete_question/<int:question_id>", methods=["POST"])
def delete_question(question_id):
    question = Question.query.get_or_404(question_id)
    Bookmark.query.filter_by(question_id=question_id).delete()     # clear bookmarks of this question
    UserAnswer.query.filter_by(question_id=question_id).delete()   # clear answers to this question
    db.session.delete(question)
    db.session.commit()
    
    flash("Question deleted successfully!", "danger")
    return redirect(request.referrer)


# Route to edit a question
@app.route("/edit_question/<int:question_id>", methods=["POST"])
def edit_question(question_id):
    question = Question.query.get_or_404(question_id)

    question.question_text = request.form["question_text"]
    question.option_a = request.form["option_a"]
    question.option_b = request.form["option_b"]
    question.option_c = request.form["option_c"]
    question.option_d = request.form["option_d"]
    question.correct_option = request.form["correct_option"]
    question.marks = request.form["marks"]

    db.session.commit()
    
    flash("Question updated successfully!", "success")
    return redirect(request.referrer)



# Route to submit an exam
@app.route("/submit_exam", methods=["POST"])
def submit_exam():
    # SECURITY: the submitting user is taken from the session, never the form,
    # so nobody can record an attempt under someone else's account.
    if 'user_id' not in session:
        flash("Please log in to submit an exam.", "error")
        return redirect(url_for("login"))
    user_id = session['user_id']

    selected_answers = request.form
    chapter_id = request.form.get("chapter_id", "").strip()
    if not chapter_id.isdigit():
        flash("Invalid submission. Chapter is missing or incorrect.", "danger")
        return redirect(url_for("user_dashboard"))
    chapter_id = int(chapter_id)

    _chapter = Chapter.query.get(chapter_id)
    if _chapter:
        ok, msg = _availability(_chapter, user_id)
        if not ok:
            flash(msg, "warning")
            return redirect(url_for("user_dashboard"))

    try:
        time_taken = int(request.form.get("time_taken") or 0)
    except ValueError:
        time_taken = 0

    questions = Question.query.filter_by(chapter_id=chapter_id).all()
    total_marks = sum(q.marks for q in questions)
    score = 0


    last_attempt = db.session.query(db.func.max(UserAnswer.attempt_number))\
        .filter_by(user_id=user_id, chapter_id=chapter_id).scalar()
    attempt_number = (last_attempt or 0) + 1 

    for question in questions:
        question_id = question.id
        user_answer = selected_answers.get(str(question_id))

        if user_answer:
            user_answer = user_answer.strip().upper()
            is_correct = user_answer == question.correct_option.strip().upper()
            if is_correct:
                score += question.marks

            answer_record = UserAnswer(
                user_id=user_id,
                chapter_id=chapter_id,
                question_id=question_id,
                selected_option=user_answer,
                is_correct=is_correct,
                attempt_number=attempt_number,
                time_taken=time_taken,
                attempted_at=datetime.now(),
            )
            db.session.add(answer_record)

    db.session.commit()

    mins, secs = divmod(max(time_taken, 0), 60)
    pct = round(score / total_marks * 100, 1) if total_marks else 0
    flash(
        "Attempt #%d submitted — %d/%d marks (%s%%) in %dm %02ds."
        % (attempt_number, score, total_marks, pct, mins, secs),
        "success",
    )
    return redirect(url_for("review_attempt", chapter_id=chapter_id, attempt_number=attempt_number))




# Route to start an exam
@app.route("/start_exam")
def start_exam():
    if 'user_id' not in session:
        flash("Please log in to take an exam.", "error")
        return redirect(url_for("login"))

    chapter_id = request.args.get("chapter_id", type=int)
    if not chapter_id:
        flash("Please select a valid exam.", "warning")
        return redirect(url_for("user_dashboard"))

    chapter = Chapter.query.get(chapter_id)
    if not chapter:
        flash("Invalid exam selected.", "danger")
        return redirect(url_for("user_dashboard"))

    user = User.query.get(session['user_id'])   # always the logged-in user
    if not user:
        flash("Please log in again.", "danger")
        return redirect(url_for("login"))

    ok, msg = _availability(chapter, user.id)
    if not ok:
        flash(msg, "warning")
        return redirect(url_for("user_dashboard"))

    questions = Question.query.filter_by(chapter_id=chapter_id).all()

    return render_template(
        "start_exam.html",
        chapter_name=chapter.name,
        chapter_id=chapter_id,
        questions=questions,
        user=user,
        time_limit=chapter.time_limit or 20,
        difficulty=chapter.difficulty or "Medium",
    )




@app.route("/admin_summary")
def admin_summary():
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('You must be logged in as admin to access summary.', 'error')
        return redirect(url_for('login'))

    total_users = User.query.filter(User.role == "User").count()

    # Pull every answer with its question / paper / subject / user in one go,
    # then score each attempt properly weighted by marks.
    rows = (
        db.session.query(UserAnswer, Question, Chapter, Subject, User)
        .join(Question, Question.id == UserAnswer.question_id)
        .join(Chapter, Chapter.id == Question.chapter_id)
        .join(Subject, Subject.id == Chapter.subject_id)
        .join(User, User.id == UserAnswer.user_id)
        .all()
    )

    attempts = {}
    for ua, q, ch, subj, usr in rows:
        key = (ua.user_id, ua.chapter_id, ua.attempt_number)
        a = attempts.setdefault(key, {
            "earned": 0, "total": 0, "username": usr.username,
            "subject": subj.examn_name, "paper": ch.name,
            "difficulty": ch.difficulty or "Medium", "attempt": ua.attempt_number,
            "passmark": ch.pass_percent if ch.pass_percent is not None else 80,
        })
        a["total"] += q.marks or 0
        if ua.is_correct:
            a["earned"] += q.marks or 0

    for a in attempts.values():
        a["score"] = round((a["earned"] / a["total"] * 100), 1) if a["total"] else 0.0

    all_attempts = list(attempts.values())
    for a in all_attempts:
        a["passed"] = a["score"] >= a["passmark"]
    quizzes_attempted = len(all_attempts)
    average_score = round(sum(a["score"] for a in all_attempts) / quizzes_attempted, 1) if quizzes_attempted else 0
    passed = sum(1 for a in all_attempts if a["passed"])
    pass_rate = round(passed / quizzes_attempted * 100, 1) if quizzes_attempted else 0

    # --- chart 1: score distribution ---
    buckets = [0, 0, 0, 0, 0]
    for a in all_attempts:
        s = a["score"]
        idx = 4 if s >= 80 else (3 if s >= 60 else (2 if s >= 40 else (1 if s >= 20 else 0)))
        buckets[idx] += 1

    # --- chart 2: average by subject ---
    by_subject = {}
    for a in all_attempts:
        by_subject.setdefault(a["subject"], []).append(a["score"])
    subject_labels = sorted(by_subject.keys())
    subject_scores = [round(sum(by_subject[s]) / len(by_subject[s]), 1) for s in subject_labels]

    # --- chart 4: average by difficulty ---
    by_diff = {}
    for a in all_attempts:
        by_diff.setdefault(a["difficulty"], []).append(a["score"])
    diff_labels = [d for d in ["Easy", "Medium", "Hard"] if d in by_diff]
    diff_scores = [round(sum(by_diff[d]) / len(by_diff[d]), 1) for d in diff_labels]

    # table rows, best first
    quiz_attempts = sorted(all_attempts, key=lambda a: a["score"], reverse=True)

    return render_template(
        "admin_summary.html",
        total_users=total_users,
        quizzes_attempted=quizzes_attempted,
        average_score=average_score,
        pass_rate=pass_rate,
        passed=passed,
        failed=quizzes_attempted - passed,
        buckets=buckets,
        subject_labels=subject_labels,
        subject_scores=subject_scores,
        diff_labels=diff_labels,
        diff_scores=diff_scores,
        quiz_attempts=quiz_attempts,
    )


@app.route('/search_dashboard', methods=['GET'])
def search_dashboard():
    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash('You must be logged in as an admin to access this page.', 'error')
        return redirect(url_for('login'))

    search_query = request.args.get('search', '').strip().lower()

    if search_query:
        subjects = Subject.query.filter(
            Subject.examn_name.ilike(f"%{search_query}%") |
            Subject.chapters.any(Chapter.name.ilike(f"%{search_query}%"))
        ).all()
    else:
        subjects = Subject.query.all()

    user = User.query.filter_by(role="admin").first()

    # --- overview numbers for the dashboard charts ---
    all_subjects = Subject.query.all()
    subj_labels, subj_qcounts = [], []
    diff_counts = {"Easy": 0, "Medium": 0, "Hard": 0}
    total_papers = 0
    total_questions = 0
    for s in all_subjects:
        n = 0
        for ch in s.chapters:
            total_papers += 1
            n += len(ch.questions)
            diff_counts[ch.difficulty if ch.difficulty in diff_counts else "Medium"] += 1
        subj_labels.append(s.examn_name)
        subj_qcounts.append(n)
        total_questions += n

    total_students = User.query.filter(User.role == "User").count()
    pending_users = User.query.filter_by(approved=False).filter(User.role != "admin").count()

    return render_template(
        "admin_dashboard.html", user=user, subjects=subjects, search_query=search_query,
        subj_labels=subj_labels, subj_qcounts=subj_qcounts,
        diff_labels=list(diff_counts.keys()), diff_values=list(diff_counts.values()),
        total_subjects=len(all_subjects), total_papers=total_papers,
        total_questions=total_questions, total_students=total_students,
        pending_users=pending_users,
    )



# ---------------- AI question generation (admin) ----------------
def _require_admin():
    return 'user_id' in session and session.get('user_role') == 'admin'


@app.route("/ai_generate", methods=["GET", "POST"])
def ai_generate():
    if not _require_admin():
        flash("You must be logged in as admin.", "error")
        return redirect(url_for("login"))

    if request.method == "POST":
        subject = (request.form.get("subject") or "").strip()
        paper = (request.form.get("paper") or "").strip()
        difficulty = request.form.get("difficulty") or "Medium"
        try:
            count = int(request.form.get("count") or 10)
        except ValueError:
            count = 10
        try:
            time_limit = int(request.form.get("time_limit") or 20)
        except ValueError:
            time_limit = 20

        if not subject or not paper:
            flash("Subject and paper name are required.", "error")
            return render_template("ai_generate.html")

        try:
            questions = generate_questions(
                subject, count, difficulty,
                current_app.config.get("GEMINI_API_KEY", ""),
                current_app.config.get("GEMINI_MODEL", "gemini-1.5-flash"),
            )
        except AIError as e:
            flash(str(e), "error")
            return render_template("ai_generate.html",
                                   subject=subject, paper=paper,
                                   difficulty=difficulty, count=count, time_limit=time_limit)

        return render_template("ai_review.html", subject=subject, paper=paper,
                               difficulty=difficulty, time_limit=time_limit,
                               questions=questions)

    return render_template("ai_generate.html")


@app.route("/ai_save", methods=["POST"])
def ai_save():
    if not _require_admin():
        flash("You must be logged in as admin.", "error")
        return redirect(url_for("login"))

    subject_name = (request.form.get("subject") or "").strip()
    paper = (request.form.get("paper") or "").strip()
    difficulty = request.form.get("difficulty") or "Medium"
    try:
        time_limit = int(request.form.get("time_limit") or 20)
    except ValueError:
        time_limit = 20
    try:
        total = int(request.form.get("count") or 0)
    except ValueError:
        total = 0

    if not subject_name or not paper:
        flash("Missing subject or paper.", "error")
        return redirect(url_for("ai_generate"))

    # reuse an existing subject with the same name, else create one
    subject = Subject.query.filter_by(examn_name=subject_name).first()
    if not subject:
        admin = User.query.filter_by(role="admin").first()
        subject = Subject(examn_name=subject_name, description="Created with AI",
                          admin_id=admin.id if admin else 1)
        db.session.add(subject)
        db.session.flush()

    chapter = Chapter(name=paper, description="%s level - %s minutes" % (difficulty, time_limit),
                      subject_id=subject.id, difficulty=difficulty, time_limit=time_limit)
    db.session.add(chapter)
    db.session.flush()

    saved = 0
    for i in range(total):
        if request.form.get("remove_%d" % i):
            continue
        qtext = (request.form.get("q_%d" % i) or "").strip()
        a = (request.form.get("a_%d" % i) or "").strip()
        b = (request.form.get("b_%d" % i) or "").strip()
        c = (request.form.get("c_%d" % i) or "").strip()
        d = (request.form.get("d_%d" % i) or "").strip()
        correct = (request.form.get("correct_%d" % i) or "A").strip().upper()[:1]
        try:
            marks = int(request.form.get("marks_%d" % i) or 1)
        except ValueError:
            marks = 1
        if not (qtext and a and b and c and d):
            continue
        if correct not in ("A", "B", "C", "D"):
            correct = "A"
        db.session.add(Question(question_text=qtext, option_a=a, option_b=b,
                                option_c=c, option_d=d, correct_option=correct,
                                marks=marks, chapter_id=chapter.id))
        saved += 1

    db.session.commit()
    flash("Saved %d AI-generated questions to '%s'." % (saved, paper), "success")
    return redirect(url_for("admin_dashboard"))


# ---------------- All papers (admin) ----------------
@app.route("/papers")
def admin_papers():
    if not _require_admin():
        flash("You must be logged in as admin.", "error")
        return redirect(url_for("login"))
    chapters = Chapter.query.all()
    return render_template("admin_papers.html", chapters=chapters)


# ---------------- Student directory (admin) ----------------
@app.route("/students")
def admin_students():
    if not _require_admin():
        flash("You must be logged in as admin.", "error")
        return redirect(url_for("login"))

    users = User.query.filter(User.role != "admin").all()
    today = datetime.today().date()
    students = []
    for u in users:
        age = None
        if u.dob:
            age = today.year - u.dob.year - ((today.month, today.day) < (u.dob.month, u.dob.day))
        attempts = (db.session.query(UserAnswer.chapter_id, UserAnswer.attempt_number)
                    .filter_by(user_id=u.id).distinct().count())
        avg = (db.session.query(func.avg(UserAnswer.is_correct * 100))
               .filter_by(user_id=u.id).scalar())
        students.append({
            "u": u,
            "age": age,
            "attempts": attempts,
            "avg": round(avg, 1) if avg else 0,
        })
    return render_template("admin_students.html", students=students)


# ---------------- Student: my attempts ----------------
def _attempt_rows(user_id):
    rows = (
        db.session.query(UserAnswer, Question, Chapter, Subject)
        .join(Question, Question.id == UserAnswer.question_id)
        .join(Chapter, Chapter.id == Question.chapter_id)
        .join(Subject, Subject.id == Chapter.subject_id)
        .filter(UserAnswer.user_id == user_id)
        .all()
    )
    attempts = {}
    for ua, q, ch, subj in rows:
        key = (ua.chapter_id, ua.attempt_number)
        a = attempts.setdefault(key, {
            "earned": 0, "total": 0, "answered": 0,
            "subject": subj.examn_name, "paper": ch.name,
            "attempt": ua.attempt_number, "difficulty": ch.difficulty or "Medium",
            "limit": ch.time_limit or 20, "time_taken": ua.time_taken or 0,
            "chapter_id": ch.id, "passmark": ch.pass_percent if ch.pass_percent is not None else 80,
            "date": ua.attempted_at,
        })
        if ua.attempted_at and (a.get("date") is None or ua.attempted_at > a["date"]):
            a["date"] = ua.attempted_at
        a["total"] += q.marks or 0
        a["answered"] += 1
        if ua.is_correct:
            a["earned"] += q.marks or 0
        if (ua.time_taken or 0) > a["time_taken"]:
            a["time_taken"] = ua.time_taken or 0
    for a in attempts.values():
        a["score"] = round((a["earned"] / a["total"] * 100), 1) if a["total"] else 0.0
        a["passed"] = a["score"] >= a["passmark"]
    return sorted(attempts.values(), key=lambda a: (a["paper"], a["attempt"]))


@app.route("/my_attempts")
def my_attempts():
    if 'user_id' not in session:
        flash("Please log in first.", "error")
        return redirect(url_for('login'))
    user = User.query.get_or_404(session['user_id'])
    attempts = _attempt_rows(user.id)
    total_time = sum(a["time_taken"] for a in attempts)
    return render_template("my_attempts.html", user=user, attempts=attempts,
                           total_time=total_time)


# ---------------- Leaderboard ----------------
@app.route("/leaderboard")
def leaderboard():
    if 'user_id' not in session:
        flash("Please log in first.", "error")
        return redirect(url_for('login'))
    me = User.query.get_or_404(session['user_id'])

    rows = (
        db.session.query(UserAnswer, Question, User)
        .join(Question, Question.id == UserAnswer.question_id)
        .join(User, User.id == UserAnswer.user_id)
        .filter(User.role == "User")
        .all()
    )
    agg = {}
    for ua, q, usr in rows:
        key = (usr.id, ua.chapter_id, ua.attempt_number)
        a = agg.setdefault(key, {"earned": 0, "total": 0, "uid": usr.id, "name": usr.username})
        a["total"] += q.marks or 0
        if ua.is_correct:
            a["earned"] += q.marks or 0

    per_user = {}
    for a in agg.values():
        pct = (a["earned"] / a["total"] * 100) if a["total"] else 0
        u = per_user.setdefault(a["uid"], {"name": a["name"], "scores": [], "uid": a["uid"]})
        u["scores"].append(pct)

    board = []
    for u in per_user.values():
        board.append({
            "uid": u["uid"], "name": u["name"],
            "attempts": len(u["scores"]),
            "avg": round(sum(u["scores"]) / len(u["scores"]), 1),
            "best": round(max(u["scores"]), 1),
        })
    board.sort(key=lambda x: (-x["avg"], -x["best"]))
    for i, b in enumerate(board, start=1):
        b["rank"] = i

    my_rank = next((b["rank"] for b in board if b["uid"] == me.id), None)
    return render_template("leaderboard.html", user=me, board=board, my_rank=my_rank)


# ---------------- Profile ----------------
@app.route("/profile")
def profile():
    if 'user_id' not in session:
        flash("Please log in first.", "error")
        return redirect(url_for('login'))
    user = User.query.get_or_404(session['user_id'])
    age = None
    if user.dob:
        today = datetime.today().date()
        age = today.year - user.dob.year - ((today.month, today.day) < (user.dob.month, user.dob.day))
    attempts = _attempt_rows(user.id)
    avg = round(sum(a["score"] for a in attempts) / len(attempts), 1) if attempts else 0
    best = round(max([a["score"] for a in attempts], default=0), 1)
    return render_template("profile.html", user=user, age=age,
                           attempts_count=len(attempts), avg=avg, best=best)


# ---------------- Review a past attempt ----------------
@app.route("/review/<int:chapter_id>/<int:attempt_number>")
def review_attempt(chapter_id, attempt_number):
    if 'user_id' not in session:
        flash("Please log in first.", "error")
        return redirect(url_for('login'))

    target_user = session['user_id']
    # admins may review any student's attempt via ?user_id=
    if session.get('user_role') == 'admin' and request.args.get('user_id'):
        try:
            target_user = int(request.args.get('user_id'))
        except ValueError:
            pass

    chapter = Chapter.query.get_or_404(chapter_id)
    subject = chapter.subject
    questions = Question.query.filter_by(chapter_id=chapter_id).all()
    answers = {ua.question_id: ua for ua in UserAnswer.query.filter_by(
        user_id=target_user, chapter_id=chapter_id, attempt_number=attempt_number).all()}

    if not answers:
        flash("No attempt found to review.", "error")
        return redirect(url_for('my_attempts'))

    items, earned, total = [], 0, 0
    for q in questions:
        ua = answers.get(q.id)
        selected = ua.selected_option if ua else None
        is_correct = bool(ua and ua.is_correct)
        total += q.marks or 0
        if is_correct:
            earned += q.marks or 0
        items.append({
            "q": q, "selected": selected, "is_correct": is_correct,
            "answered": selected is not None,
        })

    score = round(earned / total * 100, 1) if total else 0
    time_taken = next((ua.time_taken for ua in answers.values() if ua.time_taken), 0)
    bookmarked = {b.question_id for b in Bookmark.query.filter_by(user_id=target_user).all()}
    passmark = chapter.pass_percent if chapter.pass_percent is not None else 80

    return render_template("review_attempt.html",
                           user=User.query.get(target_user),
                           bookmarked=bookmarked, passed=(score >= passmark),
                           passmark=passmark, remark=_remark(score, passmark),
                           chapter=chapter, subject=subject, items=items,
                           attempt_number=attempt_number, earned=earned, total=total,
                           score=score, time_taken=time_taken,
                           correct_count=sum(1 for i in items if i["is_correct"]),
                           q_count=len(items))


# ---------- helpers for scheduling + attempt limits ----------
def _parse_dt(raw):
    if not raw:
        return None
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(raw, fmt)
        except (TypeError, ValueError):
            continue
    return None


def _availability(chapter, user_id):
    """Return (ok, message). Checks schedule window and attempt limit."""
    now = datetime.now()
    if chapter.start_at and now < chapter.start_at:
        return False, "This quiz opens on %s." % chapter.start_at.strftime("%d %b %Y, %I:%M %p")
    if chapter.end_at and now > chapter.end_at:
        return False, "This quiz closed on %s." % chapter.end_at.strftime("%d %b %Y, %I:%M %p")
    if chapter.max_attempts:
        used = (db.session.query(UserAnswer.attempt_number)
                .filter_by(user_id=user_id, chapter_id=chapter.id).distinct().count())
        if used >= chapter.max_attempts:
            return False, "You have used all %d attempt(s) for this quiz." % chapter.max_attempts
    return True, ""


# ================= BOOKMARKS =================
@app.route("/bookmark/<int:question_id>", methods=["POST"])
def toggle_bookmark(question_id):
    if 'user_id' not in session:
        return jsonify({"ok": False, "error": "login"}), 401
    uid = session['user_id']
    bm = Bookmark.query.filter_by(user_id=uid, question_id=question_id).first()
    if bm:
        db.session.delete(bm); db.session.commit()
        return jsonify({"ok": True, "bookmarked": False})
    db.session.add(Bookmark(user_id=uid, question_id=question_id)); db.session.commit()
    return jsonify({"ok": True, "bookmarked": True})


@app.route("/bookmarks")
def my_bookmarks():
    if 'user_id' not in session:
        flash("Please log in first.", "error")
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    rows = (db.session.query(Bookmark, Question, Chapter, Subject)
            .join(Question, Question.id == Bookmark.question_id)
            .join(Chapter, Chapter.id == Question.chapter_id)
            .join(Subject, Subject.id == Chapter.subject_id)
            .filter(Bookmark.user_id == user.id).all())
    items = [{"q": q, "paper": ch.name, "subject": s.examn_name} for bm, q, ch, s in rows]
    return render_template("bookmarks.html", user=user, items=items)


# ================= AI EXPLANATION =================
@app.route("/explain/<int:question_id>")
def explain(question_id):
    if 'user_id' not in session:
        return jsonify({"ok": False, "error": "login"}), 401
    q = Question.query.get_or_404(question_id)
    if q.explanation:
        return jsonify({"ok": True, "explanation": q.explanation, "cached": True})
    correct_text = {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d}.get(q.correct_option, "")
    from application.ai import explain_question, AIError
    try:
        text = explain_question(q.question_text, correct_text,
                                current_app.config.get("GEMINI_API_KEY", ""),
                                current_app.config.get("GEMINI_MODEL", "gemini-1.5-flash"))
    except AIError as e:
        return jsonify({"ok": False, "error": str(e)}), 200
    q.explanation = text
    db.session.commit()
    return jsonify({"ok": True, "explanation": text})


# ================= CSV EXPORT =================
def _require_admin_page():
    return 'user_id' in session and session.get('user_role') == 'admin'


@app.route("/export/results.csv")
def export_results():
    if not _require_admin_page():
        flash("Admins only.", "error"); return redirect(url_for("login"))
    rows = (db.session.query(UserAnswer, Question, Chapter, Subject, User)
            .join(Question, Question.id == UserAnswer.question_id)
            .join(Chapter, Chapter.id == Question.chapter_id)
            .join(Subject, Subject.id == Chapter.subject_id)
            .join(User, User.id == UserAnswer.user_id).all())
    att = {}
    for ua, q, ch, s, u in rows:
        k = (u.username, s.examn_name, ch.name, ua.attempt_number)
        a = att.setdefault(k, {"earned": 0, "total": 0, "time": 0})
        a["total"] += q.marks or 0
        if ua.is_correct: a["earned"] += q.marks or 0
        a["time"] = max(a["time"], ua.time_taken or 0)
    out = io.StringIO(); w = csv.writer(out)
    w.writerow(["User", "Subject", "Paper", "Attempt", "Marks", "Total", "Score %", "Time (s)"])
    for (user, subj, paper, attempt), a in att.items():
        pct = round(a["earned"] / a["total"] * 100, 1) if a["total"] else 0
        w.writerow([user, subj, paper, attempt, a["earned"], a["total"], pct, a["time"]])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=results.csv"})


@app.route("/export/students.csv")
def export_students():
    if not _require_admin_page():
        flash("Admins only.", "error"); return redirect(url_for("login"))
    users = User.query.filter(User.role != "admin").all()
    out = io.StringIO(); w = csv.writer(out)
    w.writerow(["Name", "Email", "DOB", "Gender", "Class", "Institution", "Location", "Approved"])
    for u in users:
        w.writerow([u.username, u.email, u.dob.strftime("%Y-%m-%d") if u.dob else "",
                    u.gender or "", u.student_class or "", u.institution or "",
                    u.location or "", "Yes" if u.approved else "No"])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=students.csv"})


# ================= CSV IMPORT (questions) =================
@app.route("/import_questions/<int:chapter_id>", methods=["POST"])
def import_questions(chapter_id):
    if not _require_admin_page():
        flash("Admins only.", "error"); return redirect(url_for("login"))
    f = request.files.get("csv_file")
    if not f or not f.filename:
        flash("Please choose a CSV file.", "error")
        return redirect(url_for("add_question", chapter_id=chapter_id))
    try:
        text = f.read().decode("utf-8-sig")
    except Exception:
        flash("Could not read the file. Use a UTF-8 CSV.", "error")
        return redirect(url_for("add_question", chapter_id=chapter_id))
    reader = csv.reader(io.StringIO(text))
    added, skipped = 0, 0
    for i, row in enumerate(reader):
        if not row or len(row) < 6:
            continue
        head = [c.strip().lower() for c in row]
        if i == 0 and ("question" in head[0]):
            continue  # header
        q = row[0].strip()
        a, b, c, d = (row[1].strip(), row[2].strip(), row[3].strip(), row[4].strip())
        correct = row[5].strip().upper()[:1]
        marks = int(row[6]) if len(row) > 6 and str(row[6]).strip().isdigit() else 1
        if not (q and a and b and c and d) or correct not in ("A", "B", "C", "D"):
            skipped += 1; continue
        db.session.add(Question(question_text=q, option_a=a, option_b=b, option_c=c, option_d=d,
                                correct_option=correct, marks=marks, chapter_id=chapter_id))
        added += 1
    db.session.commit()
    flash("Imported %d question(s)%s." % (added, (", skipped %d" % skipped) if skipped else ""), "success")
    return redirect(url_for("add_question", chapter_id=chapter_id))


# ================= PER-QUESTION ANALYTICS =================
@app.route("/analytics")
def analytics():
    if not _require_admin_page():
        flash("Admins only.", "error"); return redirect(url_for("login"))
    rows = (db.session.query(UserAnswer, Question, Chapter)
            .join(Question, Question.id == UserAnswer.question_id)
            .join(Chapter, Chapter.id == Question.chapter_id).all())
    stat = {}
    for ua, q, ch in rows:
        s = stat.setdefault(q.id, {"q": q.question_text, "paper": ch.name, "correct": 0, "total": 0})
        s["total"] += 1
        if ua.is_correct: s["correct"] += 1
    items = []
    for s in stat.values():
        s["rate"] = round(s["correct"] / s["total"] * 100, 1) if s["total"] else 0
        items.append(s)
    items.sort(key=lambda x: x["rate"])   # hardest first
    return render_template("analytics.html", items=items)


# ================= PROFILE EDIT =================
@app.route("/profile/edit", methods=["GET", "POST"])
def edit_profile():
    if 'user_id' not in session:
        flash("Please log in first.", "error")
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    if request.method == "POST":
        # --- profile photo upload ---
        f = request.files.get("avatar")
        if f and f.filename:
            ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
            if ext in ("png", "jpg", "jpeg", "webp", "gif"):
                import os, time
                adir = os.path.join(current_app.static_folder, "uploads", "avatars")
                os.makedirs(adir, exist_ok=True)
                fname = "user_%d_%d.png" % (user.id, int(time.time()))
                try:
                    from PIL import Image
                    img = Image.open(f.stream).convert("RGB")
                    w, h = img.size
                    s = min(w, h)
                    img = img.crop(((w-s)//2, (h-s)//2, (w-s)//2+s, (h-s)//2+s)).resize((256, 256))
                    img.save(os.path.join(adir, fname))
                except Exception:
                    f.stream.seek(0)
                    fname = "user_%d_%d.%s" % (user.id, int(time.time()), ext)
                    f.save(os.path.join(adir, fname))
                # remove the previous photo
                if user.avatar:
                    old = os.path.join(adir, user.avatar)
                    if os.path.exists(old):
                        try: os.remove(old)
                        except OSError: pass
                user.avatar = fname
            else:
                flash("Please upload a PNG/JPG/WEBP image.", "error")

        user.username = (request.form.get("name") or user.username).strip()
        user.gender = request.form.get("gender") or None
        user.student_class = request.form.get("student_class") or None
        user.institution = request.form.get("institution") or None
        user.location = request.form.get("location") or None
        dob = _parse_dt(request.form.get("dob"))
        if not dob and request.form.get("dob"):
            try:
                user.dob = datetime.strptime(request.form.get("dob"), "%Y-%m-%d").date()
            except ValueError:
                pass
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("profile"))
    return render_template("edit_profile.html", user=user)


# ================= CERTIFICATE (PDF) =================
def _cert_pdf(user, subject, chapter, pct, earned, total, variant="achievement",
              rank=None, participants=None, ref=""):
    from reportlab.lib.pagesizes import landscape, A4
    from reportlab.pdfgen import canvas
    from reportlab.lib.units import mm
    from reportlab.lib.colors import HexColor
    from reportlab.lib.utils import ImageReader
    import math, os

    NAVY  = HexColor("#1b2a4a")
    GOLD  = HexColor("#B8912F")
    GOLDS = HexColor("#D8BE72")
    GOLDL = HexColor("#EFE2B8")
    INK   = HexColor("#2b3a57")
    GREY  = HexColor("#8a8396")
    CREAM = HexColor("#FCFAF3")
    INDIGO= HexColor("#5b57d6")
    MINT  = HexColor("#1f9d6b")
    SILVER= HexColor("#9AA4B5")
    BRONZE= HexColor("#C0803C")

    ring = GOLD
    place_txt = ""
    if variant == "topper" and rank in (1, 2, 3):
        ring = {1: GOLD, 2: SILVER, 3: BRONZE}[rank]
        place_txt = {1: "FIRST PLACE", 2: "SECOND PLACE", 3: "THIRD PLACE"}[rank]
    is_part = (variant == "participation")
    title = "Certificate of Participation" if is_part else "Certificate of Achievement"

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A4))
    W, H = landscape(A4)
    cx = W / 2

    c.setFillColor(CREAM); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.saveState(); c.setStrokeColor(GOLD); c.setLineWidth(0.3); c.setStrokeAlpha(0.10)
    for i in range(18):
        rr = (8 + i * 4) * mm
        c.ellipse(cx - rr*1.35, (H/2) - rr, cx + rr*1.35, (H/2) + rr, fill=0, stroke=1)
    c.restoreState()
    c.saveState(); c.setFillColor(GOLD); c.setFillAlpha(0.05)
    c.setFont("Times-Bold", 230); c.drawCentredString(cx, H/2 - 80*mm + 40, "QM"); c.restoreState()
    c.saveState(); c.setFillColor(HexColor("#F4EEDC")); c.setFillAlpha(0.6)
    c.circle(0, H, 55*mm, fill=1, stroke=0); c.circle(W, 0, 55*mm, fill=1, stroke=0); c.restoreState()

    c.setStrokeColor(GOLD); c.setLineWidth(2.4); c.rect(11*mm, 11*mm, W-22*mm, H-22*mm, fill=0, stroke=1)
    c.setStrokeColor(GOLDS); c.setLineWidth(0.6); c.rect(14*mm, 14*mm, W-28*mm, H-28*mm, fill=0, stroke=1)
    c.setStrokeColor(NAVY);  c.setLineWidth(0.5); c.rect(17*mm, 17*mm, W-34*mm, H-34*mm, fill=0, stroke=1)

    def diamond(x, y, s, col):
        c.setFillColor(col); c.saveState(); c.translate(x, y); c.rotate(45)
        c.rect(-s/2, -s/2, s, s, fill=1, stroke=0); c.restoreState()
    for (x, y) in [(20*mm,20*mm),(W-20*mm,20*mm),(20*mm,H-20*mm),(W-20*mm,H-20*mm)]:
        diamond(x, y, 3.2*mm, GOLD); diamond(x, y, 1.4*mm, CREAM)

    sy = H - 44*mm
    c.setFillColor(GOLDS)
    for side in (-1, 1):
        for k in range(7):
            a = math.radians(200) + side * math.radians(20 + k*13)
            lx = cx + math.cos(a) * 17*mm; ly = sy + math.sin(a) * 17*mm
            c.saveState(); c.translate(lx, ly); c.rotate(math.degrees(a) + 90)
            c.ellipse(-1.1*mm, -3*mm, 1.1*mm, 3*mm, fill=1, stroke=0); c.restoreState()
    c.setFillColor(HexColor("#FFFFFF")); c.circle(cx, sy, 13*mm, fill=1, stroke=0)
    c.setStrokeColor(ring); c.setLineWidth(1.8); c.circle(cx, sy, 13*mm, fill=0, stroke=1)
    c.setStrokeColor(GOLDS); c.setLineWidth(0.8); c.circle(cx, sy, 10.5*mm, fill=0, stroke=1)
    try:
        emblem = os.path.join(current_app.static_folder, "apple-touch-icon.png")
        c.drawImage(ImageReader(emblem), cx-9*mm, sy-9*mm, 18*mm, 18*mm, mask="auto", preserveAspectRatio=True)
    except Exception:
        c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 14); c.drawCentredString(cx, sy-4, "QM")
    c.setFillColor(ring)
    p = c.beginPath(); p.moveTo(cx-5*mm, sy-11*mm); p.lineTo(cx-2*mm, sy-11*mm); p.lineTo(cx-3*mm, sy-19*mm); p.lineTo(cx-6.5*mm, sy-16.5*mm); p.close(); c.drawPath(p, fill=1, stroke=0)
    p = c.beginPath(); p.moveTo(cx+5*mm, sy-11*mm); p.lineTo(cx+2*mm, sy-11*mm); p.lineTo(cx+3*mm, sy-19*mm); p.lineTo(cx+6.5*mm, sy-16.5*mm); p.close(); c.drawPath(p, fill=1, stroke=0)

    c.setFillColor(GREY); c.setFont("Helvetica-Bold", 10); c.drawCentredString(cx, H-66*mm, "Q U I Z   M A S T E R")
    c.setFillColor(NAVY); c.setFont("Times-Bold", 40); c.drawCentredString(cx, H-82*mm, title)
    c.setStrokeColor(GOLD); c.setLineWidth(1)
    c.line(cx-48*mm, H-88*mm, cx-7*mm, H-88*mm); c.line(cx+7*mm, H-88*mm, cx+48*mm, H-88*mm)
    diamond(cx, H-88*mm, 3*mm, GOLD)

    # place banner for toppers
    yname = H-116*mm
    if place_txt:
        bw = 52*mm
        c.setFillColor(ring); c.setFillAlpha(0.14); c.setStrokeColor(ring); c.setStrokeAlpha(0.6); c.setLineWidth(1)
        c.roundRect(cx-bw/2, H-98*mm, bw, 8.5*mm, 4*mm, fill=1, stroke=1)
        c.setFillAlpha(1); c.setStrokeAlpha(1)
        c.setFillColor(NAVY); c.setFont("Helvetica-Bold", 11); c.drawCentredString(cx, H-95.6*mm, "★  %s  ★" % place_txt)
        c.setFillColor(GREY); c.setFont("Times-Italic", 13); c.drawCentredString(cx, H-106*mm, "This certificate is proudly presented to")
        yname = H-120*mm
    else:
        c.setFillColor(GREY); c.setFont("Times-Italic", 14); c.drawCentredString(cx, H-100*mm, "This certificate is proudly presented to")

    c.setFillColor(INDIGO); c.setFont("Times-BoldItalic", 34); c.drawCentredString(cx, yname, user.username)
    name_w = c.stringWidth(user.username, "Times-BoldItalic", 34)
    c.setStrokeColor(GOLD); c.setLineWidth(1); c.line(cx-max(name_w/2, 38*mm), yname-5*mm, cx+max(name_w/2, 38*mm), yname-5*mm)

    complete = "for participating in" if is_part else "for successfully completing"
    c.setFillColor(INK); c.setFont("Times-Roman", 14); c.drawCentredString(cx, yname-17*mm, complete)
    c.setFillColor(NAVY); c.setFont("Times-Bold", 18)
    quiz_title = chapter.name if subject.examn_name == chapter.name else ("%s  -  %s" % (subject.examn_name, chapter.name))
    c.drawCentredString(cx, yname-27*mm, quiz_title)

    # score / participation pill
    if is_part:
        pill = "Participated   -   Score  %s%%" % pct
        pillcol = NAVY
    else:
        grade = "DISTINCTION" if pct >= 90 else "MERIT"
        pill = "Score  %s%%   -   %d / %d marks   -   %s" % (pct, earned, total, grade)
        if variant == "topper" and rank and participants:
            pill = "Rank  #%d of %d   -   Score  %s%%   -   %s" % (rank, participants, pct, grade)
        pillcol = MINT if pct >= 90 else NAVY
    c.setFont("Helvetica-Bold", 12)
    pw = c.stringWidth(pill, "Helvetica-Bold", 12) + 22*mm
    c.setFillColor(HexColor("#F4E9CC")); c.setStrokeColor(GOLD); c.setLineWidth(1.1)
    c.roundRect(cx-pw/2, H-162*mm, pw, 11*mm, 5.5*mm, fill=1, stroke=1)
    c.setFillColor(pillcol); c.drawCentredString(cx, H-158.6*mm, pill)

    # footer: signature + date
    c.setFillColor(NAVY); c.setFont("Times-BoldItalic", 22); c.drawCentredString(65*mm, 36*mm, "Quiz Master")
    c.setStrokeColor(GOLD); c.setLineWidth(1)
    p = c.beginPath(); p.moveTo(40*mm, 34*mm); p.curveTo(55*mm, 30*mm, 75*mm, 42*mm, 92*mm, 33*mm); c.drawPath(p, fill=0, stroke=1)
    c.setStrokeColor(HexColor("#C9CEDA")); c.setLineWidth(0.8); c.line(38*mm, 30*mm, 92*mm, 30*mm)
    c.setFillColor(GREY); c.setFont("Helvetica", 8.5); c.drawCentredString(65*mm, 25.5*mm, "AUTHORISED SIGNATORY")
    c.setFillColor(NAVY); c.setFont("Times-Bold", 14); c.drawCentredString(W-72*mm, 35*mm, datetime.now().strftime("%d %B %Y"))
    c.setStrokeColor(HexColor("#C9CEDA")); c.setLineWidth(0.8); c.line(W-98*mm, 30*mm, W-46*mm, 30*mm)
    c.setFillColor(GREY); c.setFont("Helvetica", 8.5); c.drawCentredString(W-72*mm, 25.5*mm, "DATE OF ISSUE")

    # official navy-blue stamp
    def arc_text(ccx, ccy, radius, text, start_deg, end_deg, font, size, flip):
        c.setFont(font, size)
        n = len(text); step = 0 if n < 2 else (end_deg - start_deg) / (n - 1)
        for i, chh in enumerate(text):
            a = math.radians(start_deg + i * step)
            x = ccx + math.cos(a) * radius; y = ccy + math.sin(a) * radius
            c.saveState(); c.translate(x, y); c.rotate(math.degrees(a) + (90 if flip else -90))
            c.drawCentredString(0, 0, chh); c.restoreState()
    stx, sty, R = W-60*mm, 60*mm, 15*mm
    c.saveState(); c.translate(stx, sty); c.rotate(-11); c.translate(-stx, -sty)
    STAMP = HexColor("#1f3a8a")
    c.setStrokeColor(STAMP); c.setStrokeAlpha(0.85); c.setFillColor(STAMP); c.setFillAlpha(0.85)
    c.setLineWidth(1.6); c.circle(stx, sty, R, fill=0, stroke=1)
    c.setLineWidth(0.8); c.circle(stx, sty, R-2.4*mm, fill=0, stroke=1)
    arc_text(stx, sty, R-5.0*mm, "QUIZ  MASTER", 170, 10, "Helvetica-Bold", 7.2, False)
    arc_text(stx, sty, R-5.0*mm, "VERIFIED · OFFICIAL", 200, 340, "Helvetica-Bold", 6.6, True)
    c.setFont("Helvetica-Bold", 7); c.drawCentredString(stx, sty+4.0*mm, "★")
    c.setFont("Times-BoldItalic", 11); c.drawCentredString(stx, sty-1.2*mm, "Q M")
    c.setFont("Helvetica-Bold", 5.3); c.drawCentredString(stx, sty-5.2*mm, "SINCE 2026")
    c.setFillAlpha(1); c.setStrokeAlpha(1); c.restoreState()

    c.setFillColor(GREY); c.setFont("Helvetica", 8)
    c.drawCentredString(cx, 21*mm, "Verification ID:  %s" % (ref or ("QM-%d-%d-%s" % (chapter.id, user.id, datetime.now().strftime('%Y%m%d')))))

    c.showPage(); c.save(); buf.seek(0)
    return buf


def _chapter_ranking(chapter_id):
    """Best marks-weighted score per participant, ranked. Returns list of (user_id, username, best_pct)."""
    rows = (db.session.query(UserAnswer, Question, User)
            .join(Question, Question.id == UserAnswer.question_id)
            .join(User, User.id == UserAnswer.user_id)
            .filter(Question.chapter_id == chapter_id).all())
    agg = {}
    for ua, q, u in rows:
        k = (u.id, ua.attempt_number)
        a = agg.setdefault(k, {"uid": u.id, "name": u.username, "earned": 0, "total": 0})
        a["total"] += q.marks or 0
        if ua.is_correct:
            a["earned"] += q.marks or 0
    best = {}
    for a in agg.values():
        pct = (a["earned"] / a["total"] * 100) if a["total"] else 0
        if pct > best.get(a["uid"], {"pct": -1})["pct"]:
            best[a["uid"]] = {"pct": pct, "name": a["name"]}
    board = sorted(best.items(), key=lambda kv: -kv[1]["pct"])
    return [(uid, d["name"], round(d["pct"], 1)) for uid, d in board]


@app.route("/certificate/<int:chapter_id>/<int:attempt_number>")
def certificate(chapter_id, attempt_number):
    if 'user_id' not in session:
        flash("Please log in first.", "error"); return redirect(url_for('login'))
    uid = session['user_id']
    user = User.query.get(uid)
    chapter = Chapter.query.get_or_404(chapter_id)
    subject = chapter.subject
    answers = UserAnswer.query.filter_by(user_id=uid, chapter_id=chapter_id, attempt_number=attempt_number).all()
    if not answers:
        flash("No attempt found.", "error"); return redirect(url_for("my_attempts"))
    qmap = {q.id: q for q in Question.query.filter_by(chapter_id=chapter_id).all()}
    earned = sum(qmap[a.question_id].marks for a in answers if a.is_correct and a.question_id in qmap)
    total = sum(q.marks for q in qmap.values())
    pct = round(earned / total * 100, 1) if total else 0
    passmark = chapter.pass_percent if chapter.pass_percent is not None else 80
    if pct < passmark:
        flash("Certificate needs at least %d%% (pass mark). You scored %s%%." % (passmark, pct), "warning")
        return redirect(url_for("review_attempt", chapter_id=chapter_id, attempt_number=attempt_number))
    try:
        buf = _cert_pdf(user, subject, chapter, pct, earned, total, variant="achievement",
                        ref="QM-%d-%d-%d-%s" % (chapter.id, user.id, attempt_number, datetime.now().strftime('%Y%m%d')))
    except ImportError:
        flash("PDF support not installed. Run: pip install reportlab", "error")
        return redirect(url_for("review_attempt", chapter_id=chapter_id, attempt_number=attempt_number))
    return send_file(buf, mimetype="application/pdf", as_attachment=True,
                     download_name="certificate_%s.pdf" % chapter.name.replace(" ", "_"))


@app.route("/quiz_certificate/<int:chapter_id>")
def quiz_certificate(chapter_id):
    """End-of-quiz certificate: top 1-3 = Achievement (with place), others = Participation.
    Available once the quiz has closed (end_at passed); if no end_at, available after participating."""
    if 'user_id' not in session:
        flash("Please log in first.", "error"); return redirect(url_for('login'))
    uid = session['user_id']
    user = User.query.get(uid)
    chapter = Chapter.query.get_or_404(chapter_id)
    subject = chapter.subject

    if chapter.end_at and datetime.now() < chapter.end_at:
        flash("Final certificates are available after the quiz closes on %s." % chapter.end_at.strftime("%d %b %Y, %I:%M %p"), "warning")
        return redirect(url_for("user_dashboard"))

    board = _chapter_ranking(chapter_id)
    my = next(((i + 1, name, pct) for i, (u, name, pct) in enumerate(board) if u == uid), None)
    if not my:
        flash("You did not attempt this quiz, so no certificate is available.", "warning")
        return redirect(url_for("user_dashboard"))
    rank, _name, pct = my
    participants = len(board)
    qmap = {q.id: q for q in Question.query.filter_by(chapter_id=chapter_id).all()}
    total = sum(q.marks for q in qmap.values())
    earned = round(pct / 100 * total)

    variant = "topper" if rank <= 3 else "participation"
    try:
        buf = _cert_pdf(user, subject, chapter, pct, earned, total, variant=variant,
                        rank=rank, participants=participants,
                        ref="QM-FINAL-%d-%d-%s" % (chapter.id, user.id, datetime.now().strftime('%Y%m%d')))
    except ImportError:
        flash("PDF support not installed. Run: pip install reportlab", "error")
        return redirect(url_for("user_dashboard"))
    kind = "achievement" if variant == "topper" else "participation"
    return send_file(buf, mimetype="application/pdf", as_attachment=True,
                     download_name="%s_%s.pdf" % (kind, chapter.name.replace(" ", "_")))


@app.route("/quiz_results/<int:chapter_id>")
def quiz_results(chapter_id):
    if 'user_id' not in session:
        flash("Please log in first.", "error"); return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    chapter = Chapter.query.get_or_404(chapter_id)
    board = _chapter_ranking(chapter_id)
    closed = (not chapter.end_at) or (datetime.now() >= chapter.end_at)
    my_rank = next((i + 1 for i, (u, n, p) in enumerate(board) if u == user.id), None)
    return render_template("quiz_results.html", user=user, chapter=chapter,
                           subject=chapter.subject, board=board, closed=closed, my_rank=my_rank)


# ---------- student remark based on score vs pass mark ----------
def _remark(score, pass_percent):
    p = pass_percent if pass_percent is not None else 80
    if score >= 90:
        return {"title": "Outstanding! \U0001F31F", "msg": "Top-tier performance — you've mastered this.", "tone": "great"}
    if score >= p + 10:
        return {"title": "Excellent! \U0001F389", "msg": "Well above the pass mark. Keep this momentum.", "tone": "great"}
    if score >= p:
        return {"title": "Passed ✅", "msg": "Good work — you cleared the pass mark. Aim higher next time!", "tone": "good"}
    if score >= p - 10:
        return {"title": "So close! \U0001F4D8", "msg": "Just under the pass mark of %d%%. Revise the missed topics and retry." % p, "tone": "warn"}
    return {"title": "Needs improvement \U0001F4AA", "msg": "Below the %d%% pass mark. Review the material and give it another go — you've got this." % p, "tone": "bad"}


# ================= ADMIN: user detail, status, notes =================
@app.route("/user/<int:user_id>")
def admin_user_detail(user_id):
    if not _require_admin_page():
        flash("Admins only.", "error"); return redirect(url_for("login"))
    user = User.query.get_or_404(user_id)
    attempts = _attempt_rows(user.id)
    total_time = sum(a["time_taken"] for a in attempts)
    avg = round(sum(a["score"] for a in attempts) / len(attempts), 1) if attempts else 0
    best = round(max([a["score"] for a in attempts], default=0), 1)
    passed = sum(1 for a in attempts if a["passed"])
    age = None
    if user.dob:
        today = datetime.today().date()
        age = today.year - user.dob.year - ((today.month, today.day) < (user.dob.month, user.dob.day))
    bm = Bookmark.query.filter_by(user_id=user.id).count()
    # newest activity first
    attempts = sorted(attempts, key=lambda a: (a["date"] or datetime.min), reverse=True)
    return render_template("admin_user_detail.html", u=user, age=age, attempts=attempts,
                           total_time=total_time, avg=avg, best=best, passed=passed, bookmarks=bm)


@app.route("/user/<int:user_id>/status", methods=["POST"])
def update_user_status(user_id):
    if not _require_admin_page():
        flash("Admins only.", "error"); return redirect(url_for("login"))
    user = User.query.get_or_404(user_id)
    action = request.form.get("action")
    labels = {
        "flag":    ("flagged", "flagged for review"),
        "unflag":  ("active",  "cleared"),
        "block":   ("blocked", "blocked"),
        "unblock": ("active",  "unblocked"),
    }
    if action in labels:
        user.status = labels[action][0]
        db.session.commit()
        flash("%s has been %s." % (user.username, labels[action][1]), "success")
    return redirect(url_for("admin_user_detail", user_id=user_id))


@app.route("/user/<int:user_id>/note", methods=["POST"])
def save_user_note(user_id):
    if not _require_admin_page():
        flash("Admins only.", "error"); return redirect(url_for("login"))
    user = User.query.get_or_404(user_id)
    user.admin_note = (request.form.get("admin_note") or "").strip() or None
    db.session.commit()
    flash("Review note saved.", "success")
    return redirect(url_for("admin_user_detail", user_id=user_id))


# ================= search suggestions (autocomplete) =================
@app.route("/suggest")
def suggest():
    if 'user_id' not in session:
        return jsonify([])
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify([])
    like = f"%{q}%"
    rows = (db.session.query(Chapter, Subject)
            .join(Subject, Subject.id == Chapter.subject_id)
            .filter(db.or_(Chapter.name.ilike(like), Subject.examn_name.ilike(like)))
            .limit(8).all())
    out = []
    for ch, subj in rows:
        out.append({
            "label": ch.name,
            "sub": "%s · %s · %d Q" % (subj.examn_name, (ch.difficulty or "Medium"), len(ch.questions)),
            "url": url_for("user_dashboard", search=ch.name),
        })
    return jsonify(out)
