import os
import json
import uuid
import base64
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-in-prod")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///coffee.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

UPLOAD_FOLDER = os.path.join("static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))


# ── Models ────────────────────────────────────────────────────────────────────

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    scores = db.relationship("Score", backref="user", lazy=True)


class Score(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    photo_filename = db.Column(db.String(256), nullable=False)
    overall_score = db.Column(db.Integer, nullable=False)
    pattern = db.Column(db.String(100))
    summary = db.Column(db.Text)
    tip = db.Column(db.Text)
    feedback_json = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ── Helpers ───────────────────────────────────────────────────────────────────

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

MEDIA_TYPE_MAP = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "gif": "image/gif",
}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def score_latte_art(image_bytes: bytes, media_type: str, lang: str = "en") -> dict:
    image_data = base64.standard_b64encode(image_bytes).decode("utf-8")
    lang_instruction = (
        "Write ALL text fields (pattern, feedback text, tip, summary) in Simplified Chinese (简体中文)."
        if lang == "zh"
        else "Write all text fields in English."
    )
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        max_tokens=1500,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{media_type};base64,{image_data}"},
                    },
                    {
                        "type": "text",
                        "text": (
                            "You are an expert barista and latte art judge. "
                            "Analyze this coffee latte art photo and provide detailed scoring.\n\n"
                            f"{lang_instruction}\n\n"
                            "Score each of these 6 perspectives from 0 to 100, and provide specific text feedback:\n"
                            "1. symmetry - balance and mirror-quality of the pattern\n"
                            "2. contrast - difference between dark espresso and white milk\n"
                            "3. complexity - intricacy and number of elements in the design\n"
                            "4. execution - overall technical skill and consistency of the pour\n"
                            "5. foam_quality - milk texture, smoothness, and absence of bubbles\n"
                            "6. definition - sharpness and crispness of the lines and edges\n\n"
                            "Also provide an overall score (0-100), pattern name, summary, and improvement tip.\n\n"
                            "Respond in this exact JSON format (no markdown, raw JSON only):\n"
                            '{"score": <number>, "pattern": "<name>", '
                            '"feedback": {'
                            '"symmetry": {"score": <number>, "text": "<feedback>"},'
                            '"contrast": {"score": <number>, "text": "<feedback>"},'
                            '"complexity": {"score": <number>, "text": "<feedback>"},'
                            '"execution": {"score": <number>, "text": "<feedback>"},'
                            '"foam_quality": {"score": <number>, "text": "<feedback>"},'
                            '"definition": {"score": <number>, "text": "<feedback>"}'
                            '}, "tip": "<text>", "summary": "<1-2 sentence overall impression>"}'
                        ),
                    },
                ],
            }
        ],
        response_format={"type": "json_object"},
    )
    return json.loads(response.choices[0].message.content)


# ── Auth routes ───────────────────────────────────────────────────────────────

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        if not username or not email or not password:
            flash("All fields are required.", "error")
            return render_template("register.html")
        if User.query.filter_by(username=username).first():
            flash("Username already taken.", "error")
            return render_template("register.html")
        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "error")
            return render_template("register.html")
        pw_hash = bcrypt.generate_password_hash(password).decode("utf-8")
        user = User(username=username, email=email, password_hash=pw_hash)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        return redirect(url_for("index"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        if user and bcrypt.check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for("index"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


# ── App routes ────────────────────────────────────────────────────────────────

@app.route("/")
@login_required
def index():
    return render_template("index.html")


@app.route("/history")
@login_required
def history():
    scores = Score.query.filter_by(user_id=current_user.id).order_by(Score.created_at.desc()).all()
    entries = []
    for s in scores:
        entries.append({
            "id": s.id,
            "photo_url": url_for("static", filename=f"uploads/{s.photo_filename}"),
            "overall_score": s.overall_score,
            "pattern": s.pattern,
            "summary": s.summary,
            "tip": s.tip,
            "feedback": json.loads(s.feedback_json) if s.feedback_json else {},
            "created_at": s.created_at.strftime("%Y-%m-%d %H:%M"),
        })
    return render_template("history.html", entries=entries)


@app.route("/score", methods=["POST"])
@login_required
def score():
    if "photo" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    file = request.files["photo"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400
    if not allowed_file(file.filename):
        return jsonify({"error": "File type not allowed. Use PNG, JPG, JPEG, WEBP, or GIF"}), 400

    ext = file.filename.rsplit(".", 1)[1].lower()
    media_type = MEDIA_TYPE_MAP[ext]
    image_bytes = file.read()
    lang = request.form.get("lang", "en")

    try:
        result = score_latte_art(image_bytes, media_type, lang)

        # Save photo to disk
        user_folder = os.path.join(UPLOAD_FOLDER, str(current_user.id))
        os.makedirs(user_folder, exist_ok=True)
        filename = f"{uuid.uuid4()}.{ext}"
        filepath = os.path.join(user_folder, filename)
        with open(filepath, "wb") as f:
            f.write(image_bytes)

        # Save record to DB
        record = Score(
            user_id=current_user.id,
            photo_filename=f"{current_user.id}/{filename}",
            overall_score=result["score"],
            pattern=result.get("pattern", ""),
            summary=result.get("summary", ""),
            tip=result.get("tip", ""),
            feedback_json=json.dumps(result.get("feedback", {})),
        )
        db.session.add(record)
        db.session.commit()

        result["image"] = f"data:{media_type};base64,{base64.standard_b64encode(image_bytes).decode()}"
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": f"Scoring failed: {str(e)}"}), 500


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
