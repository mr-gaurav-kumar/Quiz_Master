import os


class Config:
    SQLALCHEMY_DATABASE_URI = 'sqlite:///gauravdatabase.db'
    SECRET_KEY = os.environ.get('SECRET_KEY', 'your-very-secret-key')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # --- AI (Google Gemini) ---
    # Get a free key at https://aistudio.google.com/apikey
    # Set it via environment variable, e.g.  set GEMINI_API_KEY=your_key   (Windows)
    # or paste it directly between the quotes below.
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
    GEMINI_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-1.5-flash')
