"""Generate multiple-choice questions with Google's Gemini API.

Only the network call lives here; the app stays plain Flask. Requires a
free API key in config (GEMINI_API_KEY). Raises AIError with a friendly
message on any failure so the route can flash it.
"""
import json


class AIError(Exception):
    pass


def generate_questions(subject, count, difficulty, api_key, model="gemini-1.5-flash"):
    if not api_key:
        raise AIError("No Gemini API key configured. Add GEMINI_API_KEY in config.py or your environment.")

    try:
        import requests
    except ImportError:
        raise AIError("The 'requests' package is not installed. Run: pip install -r requirements.txt")

    count = max(1, min(int(count), 40))
    prompt = (
        "You are an exam setter. Generate exactly %d multiple-choice questions "
        "on the topic \"%s\" at %s difficulty. Each question must have exactly four "
        "options and one correct answer. Return ONLY a JSON array, no markdown, where "
        "each element is an object with keys: question (string), a, b, c, d (strings), "
        "correct (one of \"A\",\"B\",\"C\",\"D\"), marks (integer 1 or 2). "
        "Keep questions factual and unambiguous." % (count, subject, difficulty)
    )

    url = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s" % (model, api_key)
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "response_mime_type": "application/json"},
    }

    try:
        resp = requests.post(url, json=body, timeout=60)
    except requests.RequestException as e:
        raise AIError("Could not reach the AI service: %s" % e)

    if resp.status_code != 200:
        raise AIError("AI service returned %s. Check your API key / quota." % resp.status_code)

    try:
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        items = json.loads(text)
    except (KeyError, IndexError, ValueError):
        raise AIError("The AI response could not be parsed. Please try again.")

    questions = []
    for it in items:
        try:
            correct = str(it.get("correct", "A")).strip().upper()[:1]
            if correct not in ("A", "B", "C", "D"):
                correct = "A"
            marks = it.get("marks", 1)
            marks = int(marks) if str(marks).isdigit() else 1
            questions.append({
                "question": str(it["question"]).strip(),
                "a": str(it["a"]).strip(),
                "b": str(it["b"]).strip(),
                "c": str(it["c"]).strip(),
                "d": str(it["d"]).strip(),
                "correct": correct,
                "marks": marks or 1,
            })
        except (KeyError, TypeError):
            continue

    if not questions:
        raise AIError("The AI did not return any usable questions. Try again.")
    return questions


def explain_question(question, correct_text, api_key, model="gemini-1.5-flash"):
    """Return a short explanation of why the correct option is right."""
    if not api_key:
        raise AIError("No Gemini API key configured.")
    try:
        import requests
    except ImportError:
        raise AIError("The 'requests' package is not installed.")

    prompt = (
        "In 2-3 short sentences, explain why the correct answer is right for this "
        "multiple-choice question. Be clear and factual.\n\nQuestion: %s\nCorrect answer: %s"
        % (question, correct_text)
    )
    url = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s" % (model, api_key)
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.4}}
    try:
        resp = requests.post(url, json=body, timeout=45)
    except requests.RequestException as e:
        raise AIError("Could not reach the AI service: %s" % e)
    if resp.status_code != 200:
        raise AIError("AI service returned %s." % resp.status_code)
    try:
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, ValueError):
        raise AIError("Could not parse the AI explanation.")
