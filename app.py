import os
import sqlite3
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta
from email.message import EmailMessage
from functools import wraps

from flask import (
    Flask, request, redirect, url_for, session, flash,
    render_template_string, abort
)
from werkzeug.security import generate_password_hash, check_password_hash

# ------------------------------------------------------------
# QuizNexa - standalone single-file Flask application
# ------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "quiznexa.db")

app = Flask(__name__)
app.secret_key = os.environ.get("QUIZNEXA_SECRET", secrets.token_hex(32))
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "true").lower() == "true",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=4),
)

MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
MAIL_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", MAIL_USERNAME)

STYLE = """
:root{--ink:#172033;--muted:#667085;--line:#e7eaf0;--bg:#f5f7fb;--brand:#6558d3;--brand2:#4d42b6;--white:#fff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 Inter,system-ui,Arial,sans-serif}
a{color:var(--brand);text-decoration:none}a:hover{text-decoration:underline}
.top{background:#fff;border-bottom:1px solid var(--line);padding:16px max(22px,calc((100% - 1080px)/2));display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap}
.brand{font-size:21px;font-weight:800;color:var(--ink)}.brandmark{display:inline-grid;place-items:center;background:var(--brand);color:#fff;border-radius:10px;width:31px;height:31px;margin-right:7px}
nav{display:flex;gap:17px;flex-wrap:wrap}nav a{font-weight:600;color:#475467}
.wrap{max-width:1080px;margin:34px auto;padding:0 20px}.panel{background:#fff;border:1px solid var(--line);border-radius:18px;padding:27px;box-shadow:0 8px 30px #18223008}
.narrow{max-width:520px;margin:35px auto}.eyebrow{font-size:11px;font-weight:800;letter-spacing:1.5px;color:var(--brand);text-transform:uppercase}
h1{font-size:32px;line-height:1.2;margin:9px 0 12px}h2{font-size:21px;margin:0 0 14px}p{color:var(--muted)}
.form{display:grid;gap:14px;margin-top:22px}label{display:grid;gap:6px;font-weight:650;color:#344054}
input,select,textarea{width:100%;padding:12px 13px;border:1px solid #d0d5dd;border-radius:10px;background:#fff;font:inherit;color:var(--ink)}
input:focus,select:focus,textarea:focus{outline:3px solid #6558d322;border-color:var(--brand)}
.btn,button{display:inline-flex;justify-content:center;align-items:center;border:0;border-radius:10px;padding:12px 17px;background:var(--brand);color:#fff;font:inherit;font-weight:750;cursor:pointer}
.btn:hover,button:hover{background:var(--brand2);text-decoration:none}.secondary{background:#eef0ff;color:var(--brand)}.danger{background:#b42318}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}.tile{background:#fff;border:1px solid var(--line);padding:20px;border-radius:15px}
.flash{padding:12px 15px;border-radius:10px;margin:10px 0;background:#eef4ff;color:#1849a9}.flash.error{background:#fef3f2;color:#b42318}.flash.success{background:#ecfdf3;color:#027a48}
table{width:100%;border-collapse:collapse;background:#fff}th,td{text-align:left;padding:12px;border-bottom:1px solid var(--line)}th{color:#475467}
.option{display:flex;gap:10px;align-items:center;padding:10px;border:1px solid var(--line);border-radius:10px}.option input{width:auto}
footer{text-align:center;padding:35px;color:#98a2b3;font-size:13px}
"""

BASE = """
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{ title or 'QuizNexa' }}</title><style>{{ style }}</style></head><body>
<header class="top"><a class="brand" href="{{ url_for('welcome') }}"><span class="brandmark">Q</span>QuizNexa</a>
<nav>
{% if session.get('student_id') %}<a href="{{ url_for('dashboard') }}">Dashboard</a><a href="{{ url_for('subjects') }}">Take a quiz</a><a href="{{ url_for('history') }}">History</a><a href="{{ url_for('logout') }}">Logout</a>
{% elif session.get('admin') %}<a href="{{ url_for('admin_dashboard') }}">Admin</a><a href="{{ url_for('question_bank') }}">Question bank</a><a href="{{ url_for('logout') }}">Logout</a>
{% else %}<a href="{{ url_for('login') }}">Student login</a><a href="{{ url_for('register') }}">Register</a><a href="{{ url_for('admin_login') }}">Admin</a>{% endif %}
</nav></header><main class="wrap">
{% with messages=get_flashed_messages(with_categories=true) %}{% for category,message in messages %}<div class="flash {{ category }}">{{ message }}</div>{% endfor %}{% endwith %}
{{ content|safe }}</main><footer>QuizNexa · Syllabus-based learning and assessment</footer></body></html>
"""

def page(content, title="QuizNexa"):
    return render_template_string(BASE, content=content, title=title, style=STYLE)

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS students(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL,email TEXT NOT NULL UNIQUE,mobile TEXT NOT NULL,
          reg_no TEXT NOT NULL UNIQUE,department TEXT NOT NULL,year TEXT NOT NULL,
          password_hash TEXT NOT NULL,created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS admins(
          id INTEGER PRIMARY KEY AUTOINCREMENT,username TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS questions(
          id INTEGER PRIMARY KEY AUTOINCREMENT,subject TEXT NOT NULL,question TEXT NOT NULL,
          option_a TEXT NOT NULL,option_b TEXT NOT NULL,option_c TEXT NOT NULL,option_d TEXT NOT NULL,
          answer TEXT NOT NULL,created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS attempts(
          id INTEGER PRIMARY KEY AUTOINCREMENT,student_id INTEGER NOT NULL,subject TEXT NOT NULL,
          score INTEGER NOT NULL,total INTEGER NOT NULL,attempted_at TEXT NOT NULL,
          FOREIGN KEY(student_id) REFERENCES students(id)
        );
        CREATE TABLE IF NOT EXISTS password_reset_otps(
          id INTEGER PRIMARY KEY AUTOINCREMENT,email TEXT NOT NULL,otp_hash TEXT NOT NULL,
          expires_at TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 0,sent_at TEXT NOT NULL
        );
        """)
        admin_user = os.environ.get("QUIZNEXA_ADMIN_USERNAME", "admin")
        admin_pass = os.environ.get("QUIZNEXA_ADMIN_PASSWORD", "ChangeMe123!")
        existing = con.execute("SELECT id FROM admins WHERE username=?", (admin_user,)).fetchone()
        if not existing:
            con.execute("INSERT INTO admins(username,password_hash) VALUES(?,?)",
                        (admin_user, generate_password_hash(admin_pass)))

def student_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("student_id"):
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper

def send_otp(email, otp):
    if not (MAIL_USERNAME and MAIL_PASSWORD and MAIL_SENDER):
        raise RuntimeError("Email settings are missing in Render Environment Variables.")
    msg = EmailMessage()
    msg["Subject"] = "QuizNexa password reset OTP"
    msg["From"] = MAIL_SENDER
    msg["To"] = email
    msg.set_content(f"Your QuizNexa password reset OTP is {otp}. It expires in 5 minutes. Do not share it.")
    context = ssl.create_default_context()
    with smtplib.SMTP(MAIL_SERVER, MAIL_PORT, timeout=20) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()
        server.login(MAIL_USERNAME, MAIL_PASSWORD)
        server.send_message(msg)

def otp_form():
    return page("""
    <section class="panel narrow"><div class="eyebrow">ACCOUNT RECOVERY</div><h1>Forgot password?</h1>
    <p>Enter the email address linked to your student account.</p>
    <form class="form" method="post"><label>Email address<input type="email" name="email" required></label>
    <button type="submit">Send OTP</button></form><p><a href="{{ url_for('login') }}">Back to login</a></p></section>
    """, "Forgot password")

@app.route("/")
def welcome():
    return page("""
    <section class="panel"><div class="eyebrow">WELCOME TO QUIZNEXA</div><h1>Learn. Practice. Improve.</h1>
    <p>A simple syllabus-based learning and assessment portal.</p>
    <p><a class="btn" href="{{ url_for('login') }}">Student login</a>
    <a class="btn secondary" href="{{ url_for('register') }}">Create account</a></p></section>
    """, "Welcome")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name=request.form.get("name","").strip()
        email=request.form.get("email","").strip().lower()
        mobile=request.form.get("mobile","").strip()
        reg_no=request.form.get("reg_no","").strip()
        department=request.form.get("department","").strip()
        year=request.form.get("year","").strip()
        password=request.form.get("password","")
        confirm=request.form.get("confirm_password","")
        if not all([name,email,mobile,reg_no,department,year,password]):
            flash("Please fill all fields.","error")
        elif len(mobile)!=10 or not mobile.isdigit():
            flash("Enter a valid 10-digit mobile number.","error")
        elif len(password)<8:
            flash("Password must contain at least 8 characters.","error")
        elif password!=confirm:
            flash("Passwords do not match.","error")
        else:
            try:
                with db() as con:
                    con.execute("""INSERT INTO students(name,email,mobile,reg_no,department,year,password_hash,created_at)
                    VALUES(?,?,?,?,?,?,?,?)""",(name,email,mobile,reg_no,department,year,generate_password_hash(password),datetime.utcnow().isoformat()))
                flash("Registration successful. Please log in.","success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("Email or register number is already registered.","error")
    return page("""
    <section class="panel narrow"><div class="eyebrow">GET STARTED</div><h1>Student registration</h1>
    <form method="post" class="form">
    <label>Student name<input name="name" required></label><label>Email<input type="email" name="email" required></label>
    <label>Mobile number<input name="mobile" inputmode="numeric" maxlength="10" required></label>
    <label>Register number<input name="reg_no" required></label><label>Department<input name="department" required></label>
    <label>Year<select name="year" required><option value="">Select year</option>{% for y in ['1','2','3','4'] %}<option value="{{y}}">{{y}}</option>{% endfor %}</select></label>
    <label>Password<input type="password" name="password" minlength="8" required></label>
    <label>Confirm password<input type="password" name="confirm_password" required></label><button>Create account</button>
    </form><p>Already registered? <a href="{{ url_for('login') }}">Login</a></p></section>
    """, "Register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method=="POST":
        reg_no=request.form.get("reg_no","").strip()
        password=request.form.get("password","")
        with db() as con:
            user=con.execute("SELECT * FROM students WHERE reg_no=?",(reg_no,)).fetchone()
        if user and check_password_hash(user["password_hash"],password):
            session.clear(); session.permanent=True
            session["student_id"]=user["id"]; session["student_name"]=user["name"]
            return redirect(url_for("dashboard"))
        flash("Invalid register number or password.","error")
    return page("""
    <section class="panel narrow"><div class="eyebrow">STUDENT PORTAL</div><h1>Welcome back</h1>
    <form method="post" class="form"><label>Register number<input name="reg_no" required></label>
    <label>Password<input type="password" name="password" required></label><button>Login</button></form>
    <p><a href="{{ url_for('forgot_password') }}">Forgot Password?</a></p>
    <p>New student? <a href="{{ url_for('register') }}">Register here</a></p></section>
    """, "Student login")

@app.route("/forgot-password", methods=["GET","POST"])
def forgot_password():
    if request.method=="POST":
        email=request.form.get("email","").strip().lower()
        with db() as con:
            student=con.execute("SELECT id FROM students WHERE email=?",(email,)).fetchone()
            if not student:
                flash("No student account found with that email.","error")
                return redirect(url_for("forgot_password"))
            last=con.execute("SELECT sent_at FROM password_reset_otps WHERE email=? ORDER BY id DESC LIMIT 1",(email,)).fetchone()
            if last:
                try:
                    if datetime.utcnow()-datetime.fromisoformat(last["sent_at"]) < timedelta(seconds=60):
                        flash("Please wait 60 seconds before requesting another OTP.","error")
                        return redirect(url_for("forgot_password"))
                except ValueError:
                    pass
            otp=f"{secrets.randbelow(1000000):06d}"
            try:
                send_otp(email,otp)
            except Exception as exc:
                app.logger.exception("OTP email failed")
                flash(f"Could not send OTP. Check Render email settings. ({str(exc)[:120]})","error")
                return redirect(url_for("forgot_password"))
            con.execute("INSERT INTO password_reset_otps(email,otp_hash,expires_at,attempts,sent_at) VALUES(?,?,?,?,?)",
                        (email,generate_password_hash(otp),(datetime.utcnow()+timedelta(minutes=5)).isoformat(),0,datetime.utcnow().isoformat()))
        session["reset_email"]=email
        flash("OTP sent to your email. It expires in 5 minutes.","success")
        return redirect(url_for("verify_otp"))
    return otp_form()

@app.route("/verify-otp", methods=["GET","POST"])
def verify_otp():
    email=session.get("reset_email")
    if not email: return redirect(url_for("forgot_password"))
    if request.method=="POST":
        otp=request.form.get("otp","").strip()
        with db() as con:
            row=con.execute("SELECT * FROM password_reset_otps WHERE email=? ORDER BY id DESC LIMIT 1",(email,)).fetchone()
            if not row:
                flash("Request a new OTP.","error")
            elif datetime.utcnow()>datetime.fromisoformat(row["expires_at"]):
                flash("OTP expired. Request a new one.","error")
            elif row["attempts"]>=5:
                flash("Too many attempts. Request a new OTP.","error")
            elif check_password_hash(row["otp_hash"],otp):
                session["otp_verified"]=True
                return redirect(url_for("reset_password"))
            else:
                con.execute("UPDATE password_reset_otps SET attempts=attempts+1 WHERE id=?",(row["id"],))
                flash("Incorrect OTP.","error")
    return page("""
    <section class="panel narrow"><div class="eyebrow">EMAIL VERIFICATION</div><h1>Enter OTP</h1>
    <p>Enter the 6-digit code sent to your registered email.</p>
    <form method="post" class="form"><label>6-digit OTP<input name="otp" inputmode="numeric" maxlength="6" required></label><button>Verify OTP</button></form>
    <form method="post" action="{{ url_for('resend_otp') }}"><button class="secondary">Resend OTP</button></form></section>
    ""","Verify OTP")

@app.route("/resend-otp", methods=["POST"])
def resend_otp():
    email=session.get("reset_email")
    if not email: return redirect(url_for("forgot_password"))
    with db() as con:
        last=con.execute("SELECT sent_at FROM password_reset_otps WHERE email=? ORDER BY id DESC LIMIT 1",(email,)).fetchone()
        if last and datetime.utcnow()-datetime.fromisoformat(last["sent_at"])<timedelta(seconds=60):
            flash("Please wait before requesting another OTP.","error")
            return redirect(url_for("verify_otp"))
        otp=f"{secrets.randbelow(1000000):06d}"
        try: send_otp(email,otp)
        except Exception:
            app.logger.exception("OTP resend failed")
            flash("Could not send OTP. Check email settings.","error")
            return redirect(url_for("verify_otp"))
        con.execute("INSERT INTO password_reset_otps(email,otp_hash,expires_at,attempts,sent_at) VALUES(?,?,?,?,?)",
                    (email,generate_password_hash(otp),(datetime.utcnow()+timedelta(minutes=5)).isoformat(),0,datetime.utcnow().isoformat()))
    session.pop("otp_verified",None)
    flash("A new OTP has been sent.","success")
    return redirect(url_for("verify_otp"))

@app.route("/reset-password", methods=["GET","POST"])
def reset_password():
    email=session.get("reset_email")
    if not email or not session.get("otp_verified"):
        return redirect(url_for("forgot_password"))
    if request.method=="POST":
        password=request.form.get("password","")
        confirm=request.form.get("confirm_password","")
        if len(password)<8: flash("Password must contain at least 8 characters.","error")
        elif password!=confirm: flash("Passwords do not match.","error")
        else:
            with db() as con:
                con.execute("UPDATE students SET password_hash=? WHERE email=?",(generate_password_hash(password),email))
                con.execute("DELETE FROM password_reset_otps WHERE email=?",(email,))
            session.pop("reset_email",None); session.pop("otp_verified",None)
            flash("Password changed successfully. Please log in.","success")
            return redirect(url_for("login"))
    return page("""
    <section class="panel narrow"><div class="eyebrow">NEW PASSWORD</div><h1>Reset password</h1>
    <form method="post" class="form"><label>New password<input type="password" name="password" minlength="8" required></label>
    <label>Confirm password<input type="password" name="confirm_password" required></label><button>Update password</button></form></section>
    ""","Reset password")

@app.route("/dashboard")
@student_required
def dashboard():
    sid=session["student_id"]
    with db() as con:
        student=con.execute("SELECT * FROM students WHERE id=?",(sid,)).fetchone()
        count=con.execute("SELECT COUNT(*) n FROM attempts WHERE student_id=?",(sid,)).fetchone()["n"]
    return page(f"""
    <section class="panel"><div class="eyebrow">STUDENT DASHBOARD</div><h1>Welcome, {student['name']}</h1>
    <p>{student['department']} · Year {student['year']} · Register number {student['reg_no']}</p>
    <div class="grid"><div class="tile"><h2>{count}</h2><p>Quizzes attempted</p></div>
    <div class="tile"><h2>Practice</h2><p>Choose a subject and take a quiz.</p><a class="btn" href="{url_for('subjects')}">Start quiz</a></div></div></section>
    ""","Dashboard")

@app.route("/subjects")
@student_required
def subjects():
    with db() as con:
        rows=con.execute("SELECT DISTINCT subject FROM questions ORDER BY subject").fetchall()
    if not rows:
        return page('<section class="panel"><h1>No quizzes yet</h1><p>Admin has not added questions yet.</p></section>',"Subjects")
    cards="".join(f'<div class="tile"><h2>{r["subject"]}</h2><a class="btn" href="{url_for("take_quiz",subject=r["subject"])}">Start quiz</a></div>' for r in rows)
    return page(f'<section><h1>Choose a subject</h1><div class="grid">{cards}</div></section>',"Subjects")

@app.route("/quiz/<path:subject>", methods=["GET","POST"])
@student_required
def take_quiz(subject):
    with db() as con:
        questions=con.execute("SELECT * FROM questions WHERE subject=? ORDER BY id",(subject,)).fetchall()
    if not questions:
        flash("No questions found for this subject.","error")
        return redirect(url_for("subjects"))
    if request.method=="POST":
        score=0
        for q in questions:
            if request.form.get(f"q{q['id']}","").upper()==q["answer"].upper(): score+=1
        with db() as con:
            con.execute("INSERT INTO attempts(student_id,subject,score,total,attempted_at) VALUES(?,?,?,?,?)",
                        (session["student_id"],subject,score,len(questions),datetime.utcnow().isoformat()))
        return page(f'<section class="panel"><div class="eyebrow">QUIZ RESULT</div><h1>{score} / {len(questions)}</h1><p>Your quiz has been submitted.</p><a class="btn" href="{url_for("subjects")}">Back to subjects</a></section>',"Result")
    blocks=[]
    for i,q in enumerate(questions,1):
        opts=""
        for key in "ABCD":
            opts+=f'<label class="option"><input type="radio" name="q{q["id"]}" value="{key}" required> {key}. {q["option_"+key.lower()]}</label>'
        blocks.append(f'<div class="tile"><h2>{i}. {q["question"]}</h2>{opts}</div>')
    return page(f'<section><h1>{subject} quiz</h1><form class="form" method="post">{"".join(blocks)}<button>Submit quiz</button></form></section>',"Take quiz")

@app.route("/history")
@student_required
def history():
    with db() as con:
        rows=con.execute("SELECT * FROM attempts WHERE student_id=? ORDER BY id DESC",(session["student_id"],)).fetchall()
    body="".join(f'<tr><td>{r["subject"]}</td><td>{r["score"]}/{r["total"]}</td><td>{r["attempted_at"][:16].replace("T"," ")}</td></tr>' for r in rows)
    return page(f'<section class="panel"><h1>Quiz history</h1><table><tr><th>Subject</th><th>Score</th><th>Date</th></tr>{body or "<tr><td colspan=3>No attempts yet.</td></tr>"}</table></section>',"History")

@app.route("/admin", methods=["GET","POST"])
def admin_login():
    if request.method=="POST":
        username=request.form.get("username","").strip()
        password=request.form.get("password","")
        with db() as con: admin=con.execute("SELECT * FROM admins WHERE username=?",(username,)).fetchone()
        if admin and check_password_hash(admin["password_hash"],password):
            session.clear(); session["admin"]=True; session["admin_username"]=username
            return redirect(url_for("admin_dashboard"))
        flash("Invalid admin username or password.","error")
    return page("""
    <section class="panel narrow"><div class="eyebrow">ADMIN PORTAL</div><h1>Admin login</h1>
    <form method="post" class="form"><label>Username<input name="username" required></label>
    <label>Password<input type="password" name="password" required></label><button>Login as admin</button></form></section>
    ""","Admin login")

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    with db() as con:
        students=con.execute("SELECT COUNT(*) n FROM students").fetchone()["n"]
        questions=con.execute("SELECT COUNT(*) n FROM questions").fetchone()["n"]
        attempts=con.execute("SELECT COUNT(*) n FROM attempts").fetchone()["n"]
    return page(f"""
    <section class="panel"><div class="eyebrow">ADMIN DASHBOARD</div><h1>QuizNexa administration</h1>
    <div class="grid"><div class="tile"><h2>{students}</h2><p>Students</p></div><div class="tile"><h2>{questions}</h2><p>Questions</p></div><div class="tile"><h2>{attempts}</h2><p>Attempts</p></div></div>
    <p><a class="btn" href="{url_for('question_bank')}">Manage question bank</a></p></section>
    ""","Admin dashboard")

@app.route("/admin/questions", methods=["GET","POST"])
@admin_required
def question_bank():
    if request.method=="POST":
        subject=request.form.get("subject","").strip()
        question=request.form.get("question","").strip()
        options=[request.form.get(f"option_{x.lower()}","").strip() for x in "ABCD"]
        answer=request.form.get("answer","").upper()
        if not subject or not question or not all(options) or answer not in "ABCD":
            flash("Fill every question field and choose the correct answer.","error")
        else:
            with db() as con:
                con.execute("""INSERT INTO questions(subject,question,option_a,option_b,option_c,option_d,answer,created_at)
                VALUES(?,?,?,?,?,?,?,?)""",(subject,question,*options,answer,datetime.utcnow().isoformat()))
            flash("Question added successfully.","success")
            return redirect(url_for("question_bank"))
    with db() as con: rows=con.execute("SELECT * FROM questions ORDER BY subject,id DESC").fetchall()
    table="".join(f'<tr><td>{q["subject"]}</td><td>{q["question"]}</td><td>{q["answer"]}</td></tr>' for q in rows)
    return page(f"""
    <section class="panel"><div class="eyebrow">ADMIN</div><h1>Question bank</h1>
    <form method="post" class="form"><label>Subject<input name="subject" required></label>
    <label>Question<textarea name="question" required></textarea></label>
    <label>Option A<input name="option_a" required></label><label>Option B<input name="option_b" required></label>
    <label>Option C<input name="option_c" required></label><label>Option D<input name="option_d" required></label>
    <label>Correct answer<select name="answer"><option value="A">A</option><option value="B">B</option><option value="C">C</option><option value="D">D</option></select></label>
    <button>Add question</button></form><h2 style="margin-top:30px">Existing questions</h2>
    <table><tr><th>Subject</th><th>Question</th><th>Answer</th></tr>{table or "<tr><td colspan=3>No questions added.</td></tr>"}</table></section>
    ""","Question bank")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.","success")
    return redirect(url_for("welcome"))

@app.errorhandler(404)
def not_found(_):
    return page('<section class="panel"><h1>Page not found</h1><p>The page you requested does not exist.</p><a class="btn" href="/">Go home</a></section>',"Not found"),404

with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
