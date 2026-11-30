# AI Resume Screening System

## Features
- Flask frontend (HTML/CSS) and Python backend
- SQLite candidate database
- PDF, DOCX and TXT resume upload
- Explainable required-skill coverage and TF-IDF text similarity
- Candidate dashboard, match breakdown, delete action
- No paid AI API key required

## Run on Windows
1. Install Python 3.11+ (Python 3.14 may work if all packages have compatible wheels).
2. Open Command Prompt inside this folder.
3. Run: `python -m pip install -r requirements.txt`
4. Run: `python app.py`
5. Open: http://127.0.0.1:5000

The database and uploads are created automatically on first run.

## Scoring
If job skills are detected: overall = 70% skill coverage + 30% TF-IDF similarity.
If no required skills are detected: overall = text similarity only.
The built-in skill dictionary is in `app.py`; extend `SKILL_BANK` for your domain.

## Important limitations and responsible use
This is an explainable, assistive prototype, not a validated hiring model. It does not infer personality, protected traits, age, gender, caste, religion, disability or other sensitive characteristics. Do not use the score as an automatic rejection or hiring decision. Review the original resume and assess candidates consistently against job-related criteria. Resume parsing may miss text in scanned/image-only PDFs; OCR those files first. Restrict access to this local app and protect/delete candidate data according to your organization's privacy and retention policy.
