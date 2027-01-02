


import os
import sqlite3
import secrets
import time
import json
import random

from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, abort, jsonify
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

BASE = os.path.dirname(os.path.abspath(__file__))

DB_PATH = os.path.join(BASE, "database", "quiznexa.db")

app = Flask(__name__)

app.secret_key = os.environ.get("QUIZNEXA_SECRET") or secrets.token_hex(32)

app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=4)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

SUBJECTS = [
    "Artificial Intelligence and Machine Learning",
    "Database Management Systems",
    "Theory of Computation",
    "Environmental Science and Engineering",
    "Advanced Java Programming",
    "Foundation of Data Science"
]


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

def db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")

    return con


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

def init_db():

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    syllabus_path = os.path.join(BASE, "database", "syllabus.json")

    if not os.path.exists(syllabus_path):
        raise FileNotFoundError(
            "database/syllabus.json is missing."
        )

    with db() as c:

        c.executescript("""
        CREATE TABLE IF NOT EXISTS students(
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            reg_no TEXT UNIQUE NOT NULL,
            department TEXT NOT NULL,
            year TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS admins(
            id INTEGER PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS subjects(
            id INTEGER PRIMARY KEY,
            name TEXT UNIQUE NOT NULL
        );

        CREATE TABLE IF NOT EXISTS units(
            id INTEGER PRIMARY KEY,
            subject_id INTEGER NOT NULL REFERENCES subjects(id),
            unit_no INTEGER NOT NULL,
            name TEXT NOT NULL,
            UNIQUE(subject_id, unit_no)
        );

        CREATE TABLE IF NOT EXISTS questions(
            id INTEGER PRIMARY KEY,
            subject_id INTEGER NOT NULL REFERENCES subjects(id),
            unit_id INTEGER NOT NULL REFERENCES units(id),
            difficulty TEXT NOT NULL,
            question TEXT NOT NULL,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            correct TEXT NOT NULL,
            explanation TEXT NOT NULL,
            concept TEXT NOT NULL,
            UNIQUE(subject_id, unit_id, difficulty, question)
        );

        CREATE TABLE IF NOT EXISTS attempts(
            id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL REFERENCES students(id),
            subject_id INTEGER NOT NULL REFERENCES subjects(id),
            unit_id INTEGER NOT NULL REFERENCES units(id),
            difficulty TEXT NOT NULL,
            total INTEGER NOT NULL,
            correct INTEGER NOT NULL,
            percentage REAL NOT NULL,
            duration INTEGER NOT NULL,
            started_at TEXT NOT NULL,
            submitted_at TEXT NOT NULL,
            UNIQUE(id, student_id)
        );

        CREATE TABLE IF NOT EXISTS student_answers(
            id INTEGER PRIMARY KEY,
            attempt_id INTEGER NOT NULL REFERENCES attempts(id)
                ON DELETE CASCADE,
            question_id INTEGER NOT NULL REFERENCES questions(id),
            selected TEXT,
            is_correct INTEGER NOT NULL DEFAULT 0,
            UNIQUE(attempt_id, question_id)
        );
        """)

        # Create admin only when one does not already exist.
        if not c.execute(
            "SELECT 1 FROM admins LIMIT 1"
        ).fetchone():

            admin_password = os.environ.get(
                "QUIZNEXA_ADMIN_PASSWORD"
            )

            if not admin_password:
                raise RuntimeError(
                    "Set QUIZNEXA_ADMIN_PASSWORD before "
                    "creating the first admin account."
                )

            c.execute(
                """
                INSERT INTO admins(username, password_hash)
                VALUES(?, ?)
                """,
                (
                    "admin",
                    generate_password_hash(admin_password)
                )
            )

        # Seed syllabus only when subjects are empty.
        if not c.execute(
            "SELECT 1 FROM subjects LIMIT 1"
        ).fetchone():

            seed_syllabus(c)

        c.commit()


# --------------------------------------------------
# SYLLABUS SEEDING
# --------------------------------------------------

def seed_syllabus(c):

    syllabus_path = os.path.join(
        BASE, "database", "syllabus.json"
    )

    with open(syllabus_path, encoding="utf-8") as f:
        syllabus = json.load(f)

    for sname, units in syllabus.items():

        sid = c.execute(
            "INSERT INTO subjects(name) VALUES(?)",
            (sname,)
        ).lastrowid

        for no, (uname, topics) in enumerate(units, 1):

            uid = c.execute(
                """
                INSERT INTO units(subject_id, unit_no, name)
                VALUES(?, ?, ?)
                """,
                (sid, no, uname)
            ).lastrowid

            for level in (
                "Beginner",
                "Intermediate",
                "Advanced"
            ):

                questions = build_questions(
                    sname, no, uname, topics, level
                )

                for q, opts, correct, explain, concept in questions:

                    c.execute(
                        """
                        INSERT INTO questions(
                            subject_id, unit_id, difficulty,
                            question, option_a, option_b,
                            option_c, option_d, correct,
                            explanation, concept
                        )
                        VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            sid, uid, level, q,
                            *opts, correct, explain, concept
                        )
                    )


# --------------------------------------------------
# QUESTION GENERATION
# --------------------------------------------------

def build_questions(subject, unit_no, unit_name, topics, level):

    stems = {
        "Beginner": [
            "Which concept names the main idea described here: {desc}?",
            "A student is asked to identify the syllabus term for {desc}. Which term fits?",
            "Which topic should be selected when a lesson focuses on {desc}?",
            "A revision card describes {desc}. What is its correct concept label?",
            "Which syllabus concept is being tested when learners work with {desc}?",
            "Choose the topic that best matches this learning focus: {desc}.",
            "A lecturer introduces {desc}. Which named concept belongs on the lesson heading?",
            "Which term would correctly complete this study note about {desc}?",
            "A learner must classify the idea {desc}. Which syllabus entry is appropriate?",
            "Which concept is the closest match for this introductory description: {desc}?"
        ],

        "Intermediate": [
            "A practical exercise requires students to apply {desc}. Which syllabus concept is central to the task?",
            "When analysing a case involving {desc}, which topic provides the relevant method?",
            "A lab activity is designed around {desc}. Which concept should the instructor assess?",
            "A student must choose a method for a task involving {desc}. Which syllabus topic is relevant?",
            "Which concept should be used to interpret a result associated with {desc}?",
            "A problem statement highlights {desc}. Which topic most directly addresses it?",
            "During implementation of an exercise on {desc}, which concept is being practised?",
            "Which syllabus term best categorises a solution built around {desc}?",
            "A report discusses the role of {desc}. Which topic should classify the discussion?",
            "A question tests the application of {desc}. Which concept is the intended learning area?"
        ],

        "Advanced": [
            "An assessment presents a complex case requiring {desc}. Which concept is the most precise classification?",
            "A system design must account for {desc}. Which syllabus topic forms the theoretical basis?",
            "When evaluating limitations in a solution involving {desc}, which concept is under examination?",
            "A researcher compares alternative approaches to {desc}. Which topic identifies the underlying technique?",
            "A complex scenario depends on the principles of {desc}. Which syllabus concept should be selected?",
            "Which concept would best support a technical justification involving {desc}?",
            "An examiner asks learners to diagnose an issue associated with {desc}. Which topic is most relevant?",
            "A design review focuses on the theoretical treatment of {desc}. Which concept is being evaluated?",
            "A case study requires a reasoned choice based on {desc}. Which syllabus entry captures that knowledge?",
            "Which topic represents the advanced reasoning needed for {desc}?"
        ]
    }

    descriptions = {
        "Beginner": [
            "recognising the basic definition and purpose of {t}",
            "identifying the role played by {t}",
            "understanding the central idea of {t}"
        ],

        "Intermediate": [
            "selecting an appropriate use of {t} in a practical situation",
            "applying the principles of {t} to a worked case",
            "interpreting a result produced using {t}"
        ],

        "Advanced": [
            "evaluating a design decision involving {t}",
            "reasoning about constraints and trade-offs in {t}",
            "analysing a complex case based on {t}"
        ]
    }

    all_topics = []

    try:
        path = os.path.join(BASE, "database", "syllabus.json")

        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        for units in data.values():
            for _, ts in units:
                all_topics.extend(ts)

    except Exception:
        all_topics = list(topics)

    pool = list(dict.fromkeys(
        [x for x in all_topics if x not in topics] + list(topics)
    ))

    offsets = {
        "Beginner": 0,
        "Intermediate": 3,
        "Advanced": 6
    }

    result = []

    for i in range(10):

        concept = topics[
            (i + offsets[level]) % len(topics)
        ]

        desc = descriptions[level][
            i % len(descriptions[level])
        ].format(t=concept)

        stem = stems[level][i].format(desc=desc)

        rng = random.Random(
            f"{subject}|{unit_no}|{level}|{i}|QuizNexa-v2"
        )

        distractors = [
            x for x in pool if x != concept
        ]

        if len(distractors) < 3:
            raise ValueError(
                "Not enough syllabus concepts for question options."
            )

        chosen = rng.sample(distractors, 3)

        options = chosen + [concept]
        rng.shuffle(options)

        correct = "ABCD"[options.index(concept)]

        explanation = (
            f"{concept} is the syllabus concept assessed here. "
            f"It belongs to Unit {unit_no} – {unit_name} in {subject}."
        )

        result.append((
            stem,
            options,
            correct,
            explanation,
            concept
        ))

    return result


# --------------------------------------------------
# LOGIN DECORATORS
# --------------------------------------------------

def student_required(fn):

    @wraps(fn)
    def wrapper(*a, **kw):

        if "student_id" not in session:
            return redirect(url_for("login"))

        return fn(*a, **kw)

    return wrapper


def admin_required(fn):

    @wraps(fn)
    def wrapper(*a, **kw):

        if not session.get("admin"):
            return redirect(url_for("admin_login"))

        return fn(*a, **kw)

    return wrapper


# --------------------------------------------------
# HOME
# --------------------------------------------------

@app.route("/")
def welcome():

    return render_template("welcome.html")


# --------------------------------------------------
# STUDENT REGISTRATION
# --------------------------------------------------


@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        reg = request.form.get("reg_no", "").strip().upper()
        dept = request.form.get("department", "").strip()
        year = request.form.get("year", "").strip()

        pw = request.form.get("password", "")
        confirm_pw = request.form.get("confirm_password", "")

        if not all([name, reg, dept, year, pw, confirm_pw]):

            flash(
                "Complete all fields.",
                "error"
            )

        elif len(pw) < 8:

            flash(
                "Password must contain at least 8 characters.",
                "error"
            )

        elif pw != confirm_pw:

            flash(
                "Passwords do not match.",
                "error"
            )

        else:

            try:

                with db() as c:

                    c.execute(
                        """
                        INSERT INTO students(
                            name,
                            reg_no,
                            department,
                            year,
                            password_hash
                        )
                        VALUES(?, ?, ?, ?, ?)
                        """,
                        (
                            name,
                            reg,
                            dept,
                            year,
                            generate_password_hash(pw)
                        )
                    )

                flash(
                    "Registration successful. Please log in.",
                    "success"
                )

                return redirect(url_for("login"))

            except sqlite3.IntegrityError:

                flash(
                    "Register number already exists.",
                    "error"
                )

    return render_template("register.html")


# --------------------------------------------------
# STUDENT LOGIN
# --------------------------------------------------


# STUDENT LOGIN
@app.route("/login", methods=["GET", "POST"])


def login():
    if request.method == "POST":
        reg_no = request.form.get("reg_no", "").strip().upper()
        password = request.form.get("password", "")

        if not reg_no or not password:
            flash("Please enter registration number and password.")
            return redirect(url_for("login"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("login"))

        conn = db()
        student = conn.execute(
            "SELECT * FROM students WHERE UPPER(reg_no) = ?",
            (reg_no,)
        ).fetchone()
        conn.close()

        if student and check_password_hash(student["password_hash"], password):
            session.clear()
            session.permanent = True
            session["student_id"] = student["id"]
            return redirect(url_for("dashboard"))

        flash("Invalid registration number or password.")
        return redirect(url_for("login"))

    return render_template("login.html")


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("welcome"))


# --------------------------------------------------
# STUDENT DASHBOARD
# --------------------------------------------------

@app.route("/dashboard")
@student_required
def dashboard():

    with db() as c:

        s = c.execute(
            "SELECT * FROM students WHERE id=?",
            (session["student_id"],)
        ).fetchone()

        if not s:
            session.clear()
            return redirect(url_for("login"))

        attempts = c.execute(
            """
            SELECT a.*, s.name subject, u.name unit
            FROM attempts a
            JOIN subjects s ON s.id=a.subject_id
            JOIN units u ON u.id=a.unit_id
            WHERE student_id=?
            ORDER BY id DESC LIMIT 5
            """,
            (s["id"],)
        ).fetchall()

        stats = c.execute(
            """
            SELECT COUNT(*) n,
            COALESCE(SUM(correct),0) marks,
            COALESCE(AVG(percentage),0) avg
            FROM attempts
            WHERE student_id=?
            """,
            (s["id"],)
        ).fetchone()

        performance = c.execute(
            """
            SELECT s.name, ROUND(AVG(a.percentage),1) avg
            FROM attempts a
            JOIN subjects s ON s.id=a.subject_id
            WHERE a.student_id=?
            GROUP BY s.id
            """,
            (s["id"],)
        ).fetchall()

    return render_template(
        "dashboard.html",
        student=s,
        attempts=attempts,
        stats=stats,
        performance=performance
    )


# --------------------------------------------------
# SUBJECTS
# --------------------------------------------------

@app.route("/subjects")
@student_required
def subjects():

    with db() as c:

        rows = c.execute(
            "SELECT * FROM subjects ORDER BY name"
        ).fetchall()

    return render_template(
        "subjects.html",
        subjects=rows
    )


# --------------------------------------------------
# UNITS
# --------------------------------------------------

@app.route("/units/<int:subject_id>")
@student_required
def units(subject_id):

    with db() as c:

        s = c.execute(
            "SELECT * FROM subjects WHERE id=?",
            (subject_id,)
        ).fetchone()

        if not s:
            abort(404)

        rows = c.execute(
            """
            SELECT u.*, COUNT(q.id) qcount
            FROM units u
            LEFT JOIN questions q ON q.unit_id=u.id
            WHERE u.subject_id=?
            GROUP BY u.id
            ORDER BY unit_no
            """,
            (subject_id,)
        ).fetchall()

    return render_template(
        "units.html",
        subject=s,
        units=rows
    )


# --------------------------------------------------
# DIFFICULTY LEVELS
# --------------------------------------------------

@app.route("/levels/<int:unit_id>")
@student_required
def levels(unit_id):

    with db() as c:

        u = c.execute(
            """
            SELECT u.*, s.name subject, s.id subject_id
            FROM units u
            JOIN subjects s ON s.id=u.subject_id
            WHERE u.id=?
            """,
            (unit_id,)
        ).fetchone()

        if not u:
            abort(404)

        counts = {
            r["difficulty"]: r["n"]
            for r in c.execute(
                """
                SELECT difficulty, COUNT(*) n
                FROM questions
                WHERE unit_id=?
                GROUP BY difficulty
                """,
                (unit_id,)
            )
        }

    return render_template(
        "levels.html",
        unit=u,
        counts=counts
    )


# --------------------------------------------------
# QUIZ INSTRUCTIONS
# --------------------------------------------------

@app.route("/instructions/<int:unit_id>/<difficulty>")
@student_required
def instructions(unit_id, difficulty):

    if difficulty not in (
        "Beginner", "Intermediate", "Advanced"
    ):
        abort(404)

    with db() as c:

        u = c.execute(
            """
            SELECT u.*, s.name subject
            FROM units u
            JOIN subjects s ON s.id=u.subject_id
            WHERE u.id=?
            """,
            (unit_id,)
        ).fetchone()

        count = c.execute(
            """
            SELECT COUNT(*) n
            FROM questions
            WHERE unit_id=? AND difficulty=?
            """,
            (unit_id, difficulty)
        ).fetchone()["n"]

    if not u:
        abort(404)

    return render_template(
        "instructions.html",
        unit=u,
        difficulty=difficulty,
        count=count
    )


# --------------------------------------------------
# START QUIZ
# --------------------------------------------------

@app.route("/start/<int:unit_id>/<difficulty>", methods=["POST"])
@student_required
def start_quiz(unit_id, difficulty):

    if difficulty not in (
        "Beginner", "Intermediate", "Advanced"
    ):
        abort(404)

    with db() as c:

        u = c.execute(
            "SELECT * FROM units WHERE id=?",
            (unit_id,)
        ).fetchone()

        if not u:
            abort(404)

        qs = c.execute(
            """
            SELECT id FROM questions
            WHERE unit_id=? AND difficulty=?
            ORDER BY RANDOM()
            LIMIT 10
            """,
            (unit_id, difficulty)
        ).fetchall()

    if len(qs) != 10:

        flash(
            "This level does not currently have 10 questions.",
            "error"
        )

        return redirect(
            url_for("levels", unit_id=unit_id)
        )

    now = int(time.time())

    token = secrets.token_urlsafe(16)

    session["active_quiz"] = {
        "token": token,
        "unit_id": unit_id,
        "difficulty": difficulty,
        "qids": [q["id"] for q in qs],
        "answers": {},
        "started": now,
        "deadline": now + 600
    }

    return redirect(
        url_for("quiz", index=0)
    )


# --------------------------------------------------
# QUIZ PAGE
# --------------------------------------------------

@app.route("/quiz/<int:index>", methods=["GET", "POST"])
@student_required
def quiz(index):

    quiz_data = session.get("active_quiz")

    if not quiz_data:
        return redirect(url_for("subjects"))

    if int(time.time()) >= quiz_data["deadline"]:
        return redirect(url_for("submit_quiz"))

    if request.method == "POST":

        qid = str(request.form.get("qid", ""))
        answer = request.form.get("answer", "")

        if (
            qid in [str(x) for x in quiz_data["qids"]]
            and answer in ("A", "B", "C", "D")
        ):

            quiz_data["answers"][qid] = answer
            session["active_quiz"] = quiz_data

        action = request.form.get("action", "next")

        if action == "submit":
            return redirect(url_for("confirm_submit"))

        if action == "previous":
            index = max(0, index - 1)
        else:
            index = min(9, index + 1)

        return redirect(
            url_for("quiz", index=index)
        )

    index = max(0, min(9, index))

    qid = quiz_data["qids"][index]

    with db() as c:

        q = c.execute(
            "SELECT * FROM questions WHERE id=?",
            (qid,)
        ).fetchone()

        u = c.execute(
            """
            SELECT u.*, s.name subject
            FROM units u
            JOIN subjects s ON s.id=u.subject_id
            WHERE u.id=?
            """,
            (quiz_data["unit_id"],)
        ).fetchone()

    return render_template(
        "quiz.html",
        q=q,
        index=index,
        answers=quiz_data["answers"],
        deadline=quiz_data["deadline"],
        unit=u,
        difficulty=quiz_data["difficulty"],
        qids=quiz_data["qids"]
    )


# --------------------------------------------------
# CONFIRM SUBMISSION
# --------------------------------------------------

@app.route("/confirm-submit")
@student_required
def confirm_submit():

    if not session.get("active_quiz"):
        return redirect(url_for("subjects"))

    return render_template("confirm.html")


# --------------------------------------------------
# SUBMIT QUIZ
# --------------------------------------------------

@app.route("/submit", methods=["POST", "GET"])
@student_required
def submit_quiz():

    quiz_data = session.get("active_quiz")

    if not quiz_data:
        return redirect(url_for("subjects"))

    # Prevent duplicate submission.
    session.pop("active_quiz", None)

    qids = quiz_data["qids"]
    answers = quiz_data["answers"]

    with db() as c:

        placeholders = ",".join("?" * len(qids))

        qs = c.execute(
            f"SELECT * FROM questions WHERE id IN ({placeholders})",
            qids
        ).fetchall()

        byid = {
            str(q["id"]): q for q in qs
        }

        correct = sum(
            1 for qid, answer in answers.items()
            if qid in byid
            and byid[qid]["correct"] == answer
        )

        duration = max(
            0,
            int(time.time()) - quiz_data["started"]
        )

        total = len(qids)

        pct = round(
            correct * 100 / total, 2
        )

        unit = c.execute(
            "SELECT * FROM units WHERE id=?",
            (quiz_data["unit_id"],)
        ).fetchone()

        if not unit:
            abort(404)

        attempt = c.execute(
            """
            INSERT INTO attempts(
                student_id, subject_id, unit_id,
                difficulty, total, correct,
                percentage, duration,
                started_at, submitted_at
            )
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session["student_id"],
                unit["subject_id"],
                unit["id"],
                quiz_data["difficulty"],
                total,
                correct,
                pct,
                duration,
                datetime.fromtimestamp(
                    quiz_data["started"]
                ).isoformat(timespec="seconds"),
                datetime.now().isoformat(timespec="seconds")
            )
        ).lastrowid

        for qid in qids:

            q = byid[str(qid)]

            selected = answers.get(str(qid))

            c.execute(
                """
                INSERT INTO student_answers(
                    attempt_id, question_id,
                    selected, is_correct
                )
                VALUES(?, ?, ?, ?)
                """,
                (
                    attempt,
                    qid,
                    selected,
                    int(selected == q["correct"])
                )
            )

        c.commit()

    session["last_attempt"] = attempt

    return redirect(
        url_for("result", attempt_id=attempt)
    )


# --------------------------------------------------
# RESULT
# --------------------------------------------------

@app.route("/result/<int:attempt_id>")
@student_required
def result(attempt_id):

    with db() as c:

        a = c.execute(
            """
            SELECT a.*, s.name subject, u.name unit
            FROM attempts a
            JOIN subjects s ON s.id=a.subject_id
            JOIN units u ON u.id=a.unit_id
            WHERE a.id=? AND a.student_id=?
            """,
            (attempt_id, session["student_id"])
        ).fetchone()

    if not a:
        abort(404)

    return render_template(
        "result.html",
        a=a
    )


# --------------------------------------------------
# ANSWER REVIEW
# --------------------------------------------------

@app.route("/review/<int:attempt_id>")
@student_required
def review(attempt_id):

    with db() as c:

        a = c.execute(
            """
            SELECT * FROM attempts
            WHERE id=? AND student_id=?
            """,
            (attempt_id, session["student_id"])
        ).fetchone()

        if not a:
            abort(404)

        rows = c.execute(
            """
            SELECT q.*, sa.selected, sa.is_correct
            FROM student_answers sa
            JOIN questions q ON q.id=sa.question_id
            WHERE sa.attempt_id=?
            ORDER BY q.id
            """,
            (attempt_id,)
        ).fetchall()

    return render_template(
        "review.html",
        a=a,
        questions=rows
    )


# --------------------------------------------------
# STUDENT HISTORY
# --------------------------------------------------

@app.route("/history")
@student_required
def history():

    with db() as c:

        rows = c.execute(
            """
            SELECT a.*, s.name subject, u.name unit
            FROM attempts a
            JOIN subjects s ON s.id=a.subject_id
            JOIN units u ON u.id=a.unit_id
            WHERE a.student_id=?
            ORDER BY a.id DESC
            """,
            (session["student_id"],)
        ).fetchall()

    return render_template(
        "history.html",
        attempts=rows
    )


# --------------------------------------------------
# ADMIN LOGIN
# --------------------------------------------------


# ADMIN LOGIN
@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Enter username and password.")
            return redirect(url_for("admin_login"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("admin_login"))

        conn = db()
        admin = conn.execute(
            "SELECT * FROM admins WHERE username = ?",
            (username,)
        ).fetchone()
        conn.close()

       if admin and check_password_hash(admin["password_hash"], password):
            session.clear()
            session.permanent = True
            session["admin_id"] = admin["id"]
            return redirect(url_for("admin_dashboard"))

        flash("Invalid administrator credentials.")
        return redirect(url_for("admin_login"))

    return render_template("admin.html")



# --------------------------------------------------
# ADMIN DASHBOARD
# --------------------------------------------------

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():

    with db() as c:

        totals = c.execute(
            """
            SELECT
            (SELECT COUNT(*) FROM students) students,
            (SELECT COUNT(*) FROM attempts) attempts
            """
        ).fetchone()

        students = [dict(row) for row in c.execute(
            """
            SELECT name, reg_no, department, year, created_at
            FROM students
            ORDER BY id DESC
            """
        ).fetchall()]

        recent = c.execute(
            """
            SELECT
                st.name, st.reg_no, st.department,
                s.name subject, u.name unit,
                a.difficulty, a.correct, a.total,
                a.percentage, a.submitted_at
            FROM attempts a
            JOIN students st ON st.id=a.student_id
            JOIN subjects s ON s.id=a.subject_id
            JOIN units u ON u.id=a.unit_id
            ORDER BY a.id DESC
            LIMIT 15
            """
        ).fetchall()

        leaderboard = c.execute(
            """
            SELECT
                st.name, st.reg_no, st.department,
                s.name subject, u.name unit,
                a.difficulty, a.correct, a.total,
                a.percentage, a.submitted_at
            FROM attempts a
            JOIN students st ON st.id=a.student_id
            JOIN subjects s ON s.id=a.subject_id
            JOIN units u ON u.id=a.unit_id
            ORDER BY
                a.percentage DESC,
                a.correct DESC,
                a.duration ASC
            LIMIT 20
            """
        ).fetchall()

        bysubject = c.execute(
            """
            SELECT s.name, COUNT(a.id) n
            FROM subjects s
            LEFT JOIN attempts a ON a.subject_id=s.id
            GROUP BY s.id
            """
        ).fetchall()

    return render_template(
        "admin_dashboard.html",
        totals=totals,
        students=students,
        recent=recent,
        leaderboard=leaderboard,
        bysubject=bysubject
    )


# --------------------------------------------------
# ADMIN QUESTION BANK
# --------------------------------------------------

@app.route("/admin/questions", methods=["GET", "POST"])
@admin_required
def question_bank():

    with db() as c:

        if request.method == "POST":

            data = request.form

            try:

                c.execute(
                    """
                    INSERT INTO questions(
                        subject_id, unit_id, difficulty,
                        question, option_a, option_b,
                        option_c, option_d, correct,
                        explanation, concept
                    )
                    VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        data["subject_id"],
                        data["unit_id"],
                        data["difficulty"],
                        data["question"].strip(),
                        data["a"].strip(),
                        data["b"].strip(),
                        data["c"].strip(),
                        data["d"].strip(),
                        data["correct"],
                        data["explanation"].strip(),
                        data.get("concept", "Admin-added")
                    )
                )

                c.commit()

                flash(
                    "Question added.",
                    "success"
                )

            except (sqlite3.IntegrityError, KeyError):

                flash(
                    "Duplicate question or invalid details.",
                    "error"
                )

            return redirect(
                url_for("question_bank")
            )

        subs = c.execute(
            "SELECT * FROM subjects ORDER BY name"
        ).fetchall()

        units_list = c.execute(
            """
            SELECT u.*, s.name subject
            FROM units u
            JOIN subjects s ON s.id=u.subject_id
            ORDER BY s.name, u.unit_no
            """
        ).fetchall()

        search = request.args.get("q", "").strip()
        level = request.args.get("level", "")

        sql = """
        SELECT q.*, s.name subject, u.name unit, u.unit_no
        FROM questions q
        JOIN subjects s ON s.id=q.subject_id
        JOIN units u ON u.id=q.unit_id
        WHERE 1=1
        """

        args = []

        if search:

            sql += """
            AND (q.question LIKE ? OR q.concept LIKE ?)
            """

            args += [
                f"%{search}%",
                f"%{search}%"
            ]

        if level in (
            "Beginner", "Intermediate", "Advanced"
        ):

            sql += " AND q.difficulty=?"
            args.append(level)

        sql += " ORDER BY q.id DESC LIMIT 150"

        rows = c.execute(
            sql, args
        ).fetchall()

    return render_template(
        "question_bank.html",
        subjects=subs,
        units=units_list,
        questions=rows,
        search=search,
        level=level
    )


# --------------------------------------------------
# DELETE QUESTION
# --------------------------------------------------

@app.route("/admin/questions/<int:qid>/delete", methods=["POST"])
@admin_required
def delete_question(qid):

    with db() as c:

        try:

            c.execute(
                "DELETE FROM questions WHERE id=?",
                (qid,)
            )

            c.commit()

            flash(
                "Question deleted.",
                "success"
            )

        except sqlite3.IntegrityError:

            flash(
                "This question is already used in quiz history and cannot be deleted.",
                "error"
            )

    return redirect(
        url_for("question_bank")
    )


# --------------------------------------------------
# EDIT QUESTION
# --------------------------------------------------

@app.route("/admin/questions/<int:qid>/edit", methods=["GET", "POST"])
@admin_required
def edit_question(qid):

    with db() as c:

        q = c.execute(
            "SELECT * FROM questions WHERE id=?",
            (qid,)
        ).fetchone()

        if not q:
            abort(404)

        if request.method == "POST":

            d = request.form

            try:

                c.execute(
                    """
                    UPDATE questions
                    SET question=?,
                        option_a=?,
                        option_b=?,
                        option_c=?,
                        option_d=?,
                        correct=?,
                        explanation=?
                    WHERE id=?
                    """,
                    (
                        d["question"],
                        d["a"],
                        d["b"],
                        d["c"],
                        d["d"],
                        d["correct"],
                        d["explanation"],
                        qid
                    )
                )

                c.commit()

                flash(
                    "Question updated.",
                    "success"
                )

                return redirect(
                    url_for("question_bank")
                )

            except sqlite3.IntegrityError:

                flash(
                    "Could not update duplicate question.",
                    "error"
                )

    return render_template(
        "edit_question.html",
        q=q
    )


# --------------------------------------------------
# ADMIN API - UNITS
# --------------------------------------------------

@app.route("/api/units/<int:sid>")
@admin_required
def api_units(sid):

    with db() as c:

        rows = c.execute(
            """
            SELECT id, unit_no, name
            FROM units
            WHERE subject_id=?
            ORDER BY unit_no
            """,
            (sid,)
        ).fetchall()

    return jsonify([
        dict(x) for x in rows
    ])


# --------------------------------------------------
# 404 ERROR
# --------------------------------------------------

@app.errorhandler(404)
def not_found(e):

    return render_template("404.html"), 404


# --------------------------------------------------
# DATABASE INITIALIZATION
# Runs when imported by Gunicorn also.
# --------------------------------------------------

init_db()


# --------------------------------------------------
# RUN LOCAL SERVER
# --------------------------------------------------

if __name__ == "__main__":

    print("\nQuizNexa server is ready.")
    print("Open: http://127.0.0.1:5002")

    app.run(
        host="0.0.0.0",
        port=5002,
        debug=False
    )


