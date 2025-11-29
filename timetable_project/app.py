from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import os
import random

# -------------------------------
# Flask App Setup
# -------------------------------

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "supersecret_dev_key")

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
migrate = Migrate(app, db)

# -------------------------------
# Static Upload Config
# -------------------------------

UPLOAD_FOLDER = "static/profile_pics"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# -------------------------------
# Data: Semesters with Subjects + Professors
# -------------------------------

subjects = {
    "1st": {"Maths": "Prof. X", "C Programming": "Prof. Y", "English": "Prof. Z"},
    "2nd": {"DSA": "Prof. A", "COA": "Prof. B", "Java": "Prof. C"},
    "3rd": {"DBMS": "Prof. D", "Operating Systems": "Prof. E", "Computer Networks": "Prof. F"},
    "4th": {"Software Engg": "Prof. G", "Compiler Design": "Prof. H", "AI Basics": "Prof. I"},
    "5th": {
        "Intro to e-governance": "Mr. Deepesh Dubey",
        "Internet of Things": "Ms. Priyanka Samuel",
        "Information Security": "Mr. Ram Diwedi",
        "DWD": "Ms. Chandani Sharma",
        "RET": "Mr. Anoop Mishra",
        "Major Project-I": "Mr. Manvendra Singh"
    },
    "6th": {"Cloud Computing": "Prof. J", "Data Mining": "Prof. K", "Machine Learning": "Prof. L"}
}

days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
slots = ["9.45-10.45", "10.45-11.45", "11.45-12.45", "1.30-2.30", "2.30-3.30"]

# -------------------------------
# Generate Timetable
# -------------------------------


def generate_timetable(absent_faculty=None):
    absent_faculty = set(absent_faculty or [])
    timetable = {day: {slot: {} for slot in slots} for day in days}

    for sem, sub_faculty in subjects.items():
        subs = list(sub_faculty.items())

        for day in days:
            random.shuffle(subs)
            for i, slot in enumerate(slots):
                if i < len(subs):
                    subject, faculty = subs[i]
                    if faculty in absent_faculty:
                        timetable[day][slot][sem] = "Library / Free"
                    else:
                        timetable[day][slot][sem] = f"{subject} ({faculty})"
                else:
                    timetable[day][slot][sem] = "Free"

    return timetable


# -------------------------------
# Database Models
# -------------------------------

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(10), nullable=False)
    profile_pic = db.Column(db.String(200), nullable=True)

    def __repr__(self):
        return f"<User {self.username}>"


class Timetable(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    day = db.Column(db.String(20), nullable=False)
    time = db.Column(db.String(20), nullable=False)
    subject = db.Column(db.String(200), nullable=True)
    semester = db.Column(db.String(20), nullable=True)
    professor = db.Column(db.String(100), nullable=True)

    def __repr__(self):
        return f"<Timetable {self.day} {self.time} : {self.subject}>"


class Notice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)

    def __repr__(self):
        return f"<Notice {self.title}>"


with app.app_context():
    db.create_all()


# -------------------------------
# Context Processor
# -------------------------------

@app.context_processor
def inject_user():
    return dict(
        username=session.get("username"),
        role=session.get("role"),
        profile_pic=session.get("profile_pic")
    )


# -------------------------------
# Profile Upload
# -------------------------------

@app.route("/upload_profile", methods=["POST"])
def upload_profile():
    if "username" not in session:
        return redirect(url_for("login"))

    file = request.files.get("profile_pic")
    if not file or file.filename == "":
        flash("No file selected", "warning")
        return redirect(request.referrer or url_for("teacher_dashboard"))

    if file and allowed_file(file.filename):
        ext = file.filename.rsplit(".", 1)[1].lower()
        filename = secure_filename(session["username"] + "." + ext)
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(filepath)

        user = User.query.filter_by(username=session["username"]).first()
        if user:
            user.profile_pic = filename
            db.session.commit()
            session["profile_pic"] = filename
            flash("Profile picture updated", "success")
        else:
            flash("User not found", "danger")
    else:
        flash("Invalid file type", "danger")

    return redirect(request.referrer or url_for("teacher_dashboard"))


# -------------------------------
# Routes
# -------------------------------

@app.route("/", methods=["GET", "POST"])
def index():
    absent_faculty = []
    timetable = None

    if request.method == "POST":
        absent_faculty = request.form.getlist("absent")
        timetable = generate_timetable(absent_faculty)

    faculty_list = [prof for sem in subjects.values() for prof in sem.values()]

    return render_template(
        "index.html",
        faculty_list=faculty_list,
        timetable=timetable,
        days=days,
        slots=slots,
        semesters=list(subjects.keys())
    )


@app.route("/home")
def home():
    return redirect(url_for("login"))


# ---------- Login ----------

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()

        user = User.query.filter_by(username=username).first()

        if not user or not check_password_hash(user.password, password):
            flash("Invalid username or password", "danger")
            return redirect(url_for("login"))

        session["username"] = user.username
        session["role"] = user.role
        session["profile_pic"] = user.profile_pic

        flash(f"Welcome back, {user.username}!", "success")

        if user.role == "teacher":
            return redirect(url_for("teacher_dashboard"))
        else:
            return redirect(url_for("student_dashboard"))

    return render_template("login.html")


# ---------- Register ----------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        role = request.form["role"].strip()

        if not username or not password or role not in ("student", "teacher"):
            flash("Please fill all fields", "warning")
            return redirect(url_for("register"))

        existing = User.query.filter_by(username=username).first()
        if existing:
            flash("Username already exists", "warning")
            return redirect(url_for("register"))

        hashed = generate_password_hash(password)
        new_user = User(username=username, password=hashed, role=role)
        db.session.add(new_user)
        db.session.commit()

        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


# ---------- Teacher Dashboard ----------

@app.route("/teacher_dashboard")
def teacher_dashboard():
    if session.get("role") != "teacher":
        return "❌ Access Denied"
    return render_template("teacher_dashboard.html")


# ---------- Teacher Timetable ----------

@app.route("/teacher_timetable", methods=["GET", "POST"])
def teacher_timetable():
    if session.get("role") != "teacher":
        return "❌ Access Denied"

    teacher_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    teacher_slots = ["9:45-10:45", "11:45-12:45", "12:45-1:25",
                     "1:25-2:25", "2:25-3:25", "3:25-4:25"]
    teacher_subjects = ["IOT", "IE", "IS", "DWD", "RET", "MP"]

    if request.method == "POST":
        action = request.form.get("action")

        if action == "save":
            for day in teacher_days:
                for slot in teacher_slots:
                    subject = request.form.get(f"{day}-{slot}", "").strip()

                    entry = Timetable.query.filter_by(day=day, time=slot).first()
                    if entry:
                        entry.subject = subject
                    else:
                        db.session.add(Timetable(day=day, time=slot, subject=subject))

            db.session.commit()
            flash("💾 Timetable saved successfully!", "success")

        elif action == "reset":
            Timetable.query.delete()
            db.session.commit()
            flash("🔄 Timetable reset successfully!", "success")

        return redirect(url_for("teacher_timetable"))

    timetable = {}
    entries = Timetable.query.all()

    for entry in entries:
        timetable.setdefault(entry.day, {})[entry.time] = entry.subject

    return render_template(
        "teacher_timetable.html",
        days=teacher_days,
        slots=teacher_slots,
        subjects=teacher_subjects,
        timetable=timetable
    )


# ---------- Student Dashboard ----------

@app.route("/student_dashboard")
def student_dashboard():
    if session.get("role") != "student":
        return "❌ Access Denied"
    return render_template("student_dashboard.html")


# ---------- Student Timetable ----------

@app.route("/student_timetable")
def student_timetable():
    if session.get("role") != "student":
        return "❌ Access Denied"

    student_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    student_slots = ["9:45-10:45", "11:45-12:45", "12:45-1:25",
                     "1:25-2:25", "2:25-3:25", "3:25-4:25"]

    timetable = {}
    entries = Timetable.query.all()

    for entry in entries:
        timetable.setdefault(entry.day, {})[entry.time] = entry.subject

    return render_template(
        "student_timetable.html",
        days=student_days,
        slots=student_slots,
        timetable=timetable
    )


# ---------- Teacher Notices ----------

@app.route("/teacher_notices", methods=["GET", "POST"])
def teacher_notices():
    if session.get("role") != "teacher":
        return "❌ Access Denied (Teachers only)"

    if request.method == "POST":
        action = request.form.get("action")
        notice_id = request.form.get("notice_id")

        if action == "add":
            title = request.form.get("title")
            content = request.form.get("content")

            if title and content:
                db.session.add(Notice(title=title, content=content))
                db.session.commit()
                flash("✅ Notice added!", "success")

        elif action == "edit" and notice_id:
            notice = Notice.query.get(notice_id)
            if notice:
                notice.title = request.form.get("title")
                notice.content = request.form.get("content")
                db.session.commit()
                flash("✏️ Notice updated!", "success")

        elif action == "delete" and notice_id:
            notice = Notice.query.get(notice_id)
            if notice:
                db.session.delete(notice)
                db.session.commit()
                flash("🗑️ Notice deleted!", "success")

        return redirect(url_for("teacher_notices"))

    return render_template("notices.html", notices=Notice.query.all())


# ---------- Student Notices ----------

@app.route("/student_notices")
def student_notices():
    if session.get("role") != "student":
        return "❌ Access Denied (Students only)"
    return render_template("student_notices.html", notices=Notice.query.all())


# ---------- Logout ----------

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully", "info")
    return redirect(url_for("login"))


# -------------------------------
# Professor Timetable
# -------------------------------

professors = {
    "Mr. Deepesh Dubey": {"subject": "Intro to e-governance", "semester": "5th"},
    "Ms. Priyanka Samuel": {"subject": "Internet of Things", "semester": "5th"},
    "Mr. Ram Diwedi": {"subject": "Information Security", "semester": "5th"},
    "Ms. Chandani Sharma": {"subject": "DWD", "semester": "5th"},
    "Mr. Anoop Mishra": {"subject": "RET", "semester": "5th"},
    "Mr. Manvendra Singh": {"subject": "Major Project-I", "semester": "5th"},
}

prof_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
prof_slots = ["9.45-10.45", "10.45-11.45", "11.45-12.45", "1.30-2.30", "2.30-3.30 "]


def generate_professor_timetable():
    timetable = {day: {slot: None for slot in prof_slots} for day in prof_days}
    assigned = {day: set() for day in prof_days}

    prof_items = list(professors.items())
    random.shuffle(prof_items)

    for day in prof_days:
        available_slots = prof_slots[:]
        random.shuffle(available_slots)

        for prof, details in prof_items:
            if not available_slots:
                break

            slot = available_slots.pop(0)

            if prof not in assigned[day]:
                timetable[day][slot] = {
                    "professor": prof,
                    "subject": details["subject"],
                    "semester": details["semester"]
                }
                assigned[day].add(prof)

    return timetable


@app.route("/professor_timetable")
def professor_timetable():
    if session.get("role") != "teacher":
        return "❌ Access Denied (Teachers only)"

    timetable = generate_professor_timetable()

    return render_template(
        "professor_timetable.html",
        timetable=timetable,
        days=prof_days,
        slots=prof_slots
    )


# -------------------------------
# Run App
# -------------------------------

if __name__ == "__main__":
    print("Starting Flask server...")
    app.run(debug=True)
