import os, re, sqlite3, math
from datetime import datetime
from collections import Counter
from flask import Flask, render_template, request, redirect, url_for, flash, g
from werkzeug.utils import secure_filename
from pypdf import PdfReader
from docx import Document

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DB_PATH = os.path.join(BASE_DIR, "resume_screening.db")
ALLOWED = {"pdf", "docx", "txt"}
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-development-key")
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

SKILL_BANK = {
    "python","java","javascript","typescript","c++","c#","sql","sqlite","mysql","postgresql",
    "flask","django","fastapi","react","angular","vue","html","css","bootstrap","node.js",
    "machine learning","deep learning","nlp","computer vision","tensorflow","pytorch",
    "scikit-learn","pandas","numpy","power bi","tableau","excel","aws","azure","gcp",
    "docker","kubernetes","git","github","rest api","api","linux","cybersecurity",
    "data analysis","data science","statistics","communication","project management",
    "agile","scrum","testing","selenium","automation","salesforce"," accounting",
    "marketing","seo","content writing","financial analysis","ui/ux","figma"
}

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    conn = g.pop("db", None)
    if conn is not None: conn.close()

def init_db():
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS candidates(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, email TEXT, filename TEXT NOT NULL,
            resume_text TEXT NOT NULL, job_title TEXT NOT NULL,
            score REAL NOT NULL, skill_score REAL NOT NULL,
            similarity REAL NOT NULL, matched_skills TEXT,
            missing_skills TEXT, created_at TEXT NOT NULL)""")

def extract_text(path, ext):
    if ext == "pdf":
        reader = PdfReader(path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if ext == "docx":
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()

def tokenize(text):
    return re.findall(r"[a-zA-Z][a-zA-Z0-9+#./-]*", (text or "").lower())

def tfidf_cosine(a, b):
    """Small, dependency-light TF-IDF cosine similarity for transparent screening."""
    ta, tb = tokenize(a), tokenize(b)
    if not ta or not tb: return 0.0
    ca, cb = Counter(ta), Counter(tb)
    vocab = set(ca) | set(cb)
    docs = [set(ta), set(tb)]
    dot = na = nb = 0.0
    for term in vocab:
        df = sum(term in d for d in docs)
        idf = math.log(1 + 2 / (1 + df)) + 1
        va, vb = ca[term] * idf, cb[term] * idf
        dot += va * vb; na += va * va; nb += vb * vb
    return dot / (math.sqrt(na) * math.sqrt(nb)) if na and nb else 0.0

def find_skills(text, custom_skills=""):
    low = (text or "").lower()
    skills = set()
    for s in SKILL_BANK:
        if re.search(r"(?<![a-z0-9])" + re.escape(s) + r"(?![a-z0-9])", low):
            skills.add(s.strip())
    for s in [x.strip().lower() for x in custom_skills.split(",") if x.strip()]:
        if re.search(r"(?<![a-z0-9])" + re.escape(s) + r"(?![a-z0-9])", low):
            skills.add(s)
    return skills

def candidate_name(text, fallback):
    # Avoid guessing identity from arbitrary text; use filename unless user edits name.
    return os.path.splitext(fallback)[0].replace("_", " ").replace("-", " ").strip().title()

@app.route("/")
def index():
    rows = db().execute("SELECT * FROM candidates ORDER BY score DESC, created_at DESC").fetchall()
    stats = db().execute("SELECT COUNT(*) total, ROUND(AVG(score),1) avg FROM candidates").fetchone()
    return render_template("index.html", candidates=rows, stats=stats)

@app.route("/screen", methods=["GET","POST"])
def screen():
    if request.method == "POST":
        job_title = request.form.get("job_title","").strip()
        job_desc = request.form.get("job_description","").strip()
        custom = request.form.get("required_skills","").strip()
        name_override = request.form.get("candidate_name","").strip()
        email = request.form.get("candidate_email","").strip()
        upload = request.files.get("resume")
        if not job_title or not job_desc or not upload or not upload.filename:
            flash("Job title, job description आणि resume file आवश्यक आहेत.", "error")
            return redirect(url_for("screen"))
        original = secure_filename(upload.filename)
        ext = original.rsplit(".",1)[-1].lower() if "." in original else ""
        if ext not in ALLOWED:
            flash("फक्त PDF, DOCX किंवा TXT फाइल अपलोड करा.", "error")
            return redirect(url_for("screen"))
        stored = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{original}"
        path = os.path.join(UPLOAD_DIR, stored)
        upload.save(path)
        try:
            resume = extract_text(path, ext)
            if len(resume.strip()) < 30:
                raise ValueError("Resume मधून पुरेसा text मिळाला नाही. Scanned PDF असल्यास OCR केलेली PDF वापरा.")
            required = find_skills(job_desc, custom)
            present = find_skills(resume, custom)
            # If no skills were detected, similarity remains available but skill score is neutral.
            matched = sorted(required & present)
            missing = sorted(required - present)
            skill_score = (len(matched)/len(required)*100) if required else 0.0
            similarity = tfidf_cosine(job_desc, resume) * 100
            score = (0.70 * skill_score + 0.30 * similarity) if required else similarity
            name = name_override or candidate_name(resume, original)
            db().execute("""INSERT INTO candidates
                (name,email,filename,resume_text,job_title,score,skill_score,similarity,matched_skills,missing_skills,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (name,email,stored,resume,job_title,round(score,1),round(skill_score,1),round(similarity,1),
                 ", ".join(matched),", ".join(missing),datetime.now().isoformat(timespec="seconds")))
            db().commit()
            flash("Resume screening पूर्ण झाले. निकाल खाली dashboard मध्ये दिसेल.", "success")
            return redirect(url_for("index"))
        except Exception as e:
            if os.path.exists(path): os.remove(path)
            flash(str(e), "error")
            return redirect(url_for("screen"))
    return render_template("screen.html")

@app.route("/candidate/<int:candidate_id>")
def detail(candidate_id):
    row = db().execute("SELECT * FROM candidates WHERE id=?", (candidate_id,)).fetchone()
    if not row: return "Candidate not found", 404
    return render_template("detail.html", c=row)

@app.route("/delete/<int:candidate_id>", methods=["POST"])
def delete(candidate_id):
    row = db().execute("SELECT filename FROM candidates WHERE id=?", (candidate_id,)).fetchone()
    if row:
        path=os.path.join(UPLOAD_DIR,row["filename"])
        if os.path.exists(path): os.remove(path)
        db().execute("DELETE FROM candidates WHERE id=?", (candidate_id,))
        db().commit()
        flash("Candidate record deleted.", "success")
    return redirect(url_for("index"))

@app.errorhandler(413)
def too_large(_):
    flash("File size 10 MB पेक्षा कमी असावी.", "error")
    return redirect(url_for("screen"))

with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
