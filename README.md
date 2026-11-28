<p align="center">
  <img src="static/quizmaster-logo-light.png" alt="Quiz Master logo" width="520">
</p>

<h1 align="center">Quiz Master</h1>
<p align="center"><b>AI-Powered Online Examination Platform</b></p>

<p align="center">
  🌐 <b>Live demo &nbsp;→&nbsp; <a href="https://quiz-master-3me2.onrender.com">quiz-master-3me2.onrender.com</a></b>
</p>

<p align="center">
  <b>Try it instantly — demo logins</b><br>
  👤 &nbsp;Student &nbsp;·&nbsp; <code>priya@gmail.com</code> &nbsp;/&nbsp; <code>priya@123</code><br>
  🛠️ &nbsp;Admin &nbsp;&nbsp;&nbsp;·&nbsp; <code>admin@gmail.com</code> &nbsp;/&nbsp; <code>admin</code>
</p>

---

A full-stack exam platform built with **Flask**. Admins create quizzes (manually
or with AI), students take timed exams, and the system handles scoring, analytics,
ranking, and automatic **PDF certificates**.

> **Tech:** Flask · SQLAlchemy · SQLite · Jinja2 · Bootstrap 5 · vanilla JavaScript ·
> Chart.js · Google Gemini API · ReportLab · Pillow · Docker

---

## ✨ Features

**For students**
- Timed, single-screen exams with a fixed countdown and **auto-submit on timeout**
- **Focus mode** (one question at a time) with Mark / Clear / Skip and a question palette
- **Live search** with autocomplete suggestions across all exams
- Attempt history, per-question **review** (correct vs your answer), bookmarks
- Progress dashboard with **6 charts** + **global rank / percentile**
- **PDF certificates** — instant on passing, plus ranked awards when a quiz closes
- Profile with avatar upload · **dark / light theme**

**For admins**
- Create a quiz by **subject · no. of questions · level · time**, or **generate it with AI**
- Set **passing marks**, **retake limits**, and a **schedule** (open/close windows)
- Add / edit / delete questions, **bulk CSV import**, CSV export of results & students
- Student directory with full per-user activity, **flag / block / notes**
- Approvals, summary charts, and **per-question analytics**

**AI (Google Gemini)**
- Auto-generate MCQ papers with an admin **review-and-edit** step
- On-demand explanations for wrong answers
- Graceful fallback when no API key is configured

---

## 🚀 Run locally

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000**

**Default admin:** `admin@gmail.com` / `admin`

### 🔑 Configuration (secrets stay out of git)

Copy the example file and fill in your own values — `.env` is **gitignored**, so your
keys are never committed.

```bash
cp .env.example .env        # Windows: copy .env.example .env
```

```ini
SECRET_KEY=a-long-random-string
GEMINI_API_KEY=your_gemini_api_key_here   # optional — enables AI features
GEMINI_MODEL=gemini-1.5-flash
```

The app loads `.env` automatically on startup. Get a free Gemini key at
<https://aistudio.google.com/apikey>. Without a key the app runs fine; only the
AI generation/explanation features are disabled.

---

## 🗂️ Project structure

```
quiz_master_21f2000615/
├── app.py                  # App factory, DB bootstrap, self-healing schema, seed data
├── application/
│   ├── config.py           # Config (reads SECRET_KEY / GEMINI_API_KEY from env)
│   ├── database.py         # SQLAlchemy instance
│   ├── models.py           # User, Subject, Chapter, Question, UserAnswer, Bookmark
│   ├── routes.py           # All routes (auth, exams, admin, AI, certificates)
│   └── ai.py               # Google Gemini integration
├── templates/              # Jinja2 templates (user_base / admin_base inheritance)
├── static/                 # style.css design system, JS, uploads
├── test_app.py             # 53 end-to-end tests
├── requirements.txt · Procfile · render.yaml · runtime.txt · Dockerfile
└── .env.example            # Copy to .env and add your keys
```

---

## 🧪 Tests

```bash
python test_app.py
```
**53 automated end-to-end tests**, run under strict foreign-key enforcement
(auth, security, exams, bookmarks, AI, certificates, awards, cascading deletes).

---

## 🐳 Docker

```bash
docker build -t quizmaster .
docker run -e GEMINI_API_KEY=your_key -p 5000:5000 quizmaster
```

---

## 📦 Deploy (Render)

1. Push this repo to GitHub.
2. On render.com → **New → Blueprint**, select the repo (uses `render.yaml`).
3. Add the `GEMINI_API_KEY` env var in the dashboard (optional, for AI).
4. Deploy — your live URL appears when the build finishes.

**Currently live at:** <https://quiz-master-3me2.onrender.com>

> Note: on the free tier the SQLite database is ephemeral and re-seeds its 10
> sample exams on each restart.

---

## 👤 Author

**Gaurav Kumar** — B.S. Data Science & Applications, IIT Madras

- 📧 Email: [gauravkr.pro@gmail.com](mailto:gauravkr.pro@gmail.com)
- 💼 LinkedIn: [gaurav-k-sinha](https://www.linkedin.com/in/gaurav-k-sinha/)

---

## 📄 License

MIT — see [LICENSE](LICENSE).
