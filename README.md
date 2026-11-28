# 🎓 Quiz Master — AI-Powered Online Examination Platform

A full-stack exam platform built with **Flask**. Admins create quizzes (manually
or with AI), students take timed exams, and the system handles scoring, analytics,
ranking, and automatic **PDF certificates**.

> Tech: Flask · SQLAlchemy · SQLite · Jinja2 · Bootstrap 5 · vanilla JavaScript ·
> Chart.js · Google Gemini API · ReportLab · Docker

---

## ✨ Features

**For students**
- Timed, single-screen exams with a fixed countdown and **auto-submit on timeout**
- **Focus mode** (one question at a time) with Mark / Clear / Skip and a question palette
- Attempt history, per-question **review** (correct vs your answer), bookmarks
- Progress dashboard with **6 charts** + **global rank / percentile**
- **PDF certificates** — instant on passing, plus ranked awards when a quiz closes

**For admins**
- Create a quiz by **subject · no. of questions · level · time**, or **generate it with AI**
- Set **retake limits** and **schedule** (open/close windows)
- Add / edit / delete questions, **bulk CSV import**, CSV export of results & students
- Approvals, student directory, summary charts, and **per-question analytics**

**AI (Google Gemini)**
- Auto-generate MCQ papers with an admin **review-and-edit** step
- On-demand explanations for wrong answers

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

Open http://127.0.0.1:5000

**Default admin:** `admin@gmail.com` / `admin`

**AI features** (optional): get a free key from Google AI Studio and set it:
```bash
# Windows
set GEMINI_API_KEY=your_key
# macOS/Linux
export GEMINI_API_KEY=your_key
```

---

## 🧪 Tests

```bash
python test_app.py
```
53 automated end-to-end tests (run under strict foreign-key enforcement).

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

> Note: on the free tier the SQLite database is ephemeral and re-seeds its 10
> sample exams on each restart.

---

## 📄 License

MIT — see [LICENSE](LICENSE).
