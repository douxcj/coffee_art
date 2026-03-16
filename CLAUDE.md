# Coffee Latte Art Scorer — Project Notes

## What This App Does
A Flask web app where users upload latte art photos and receive AI-powered scoring via OpenAI GPT-4o-mini (vision). Users must register and log in; all scores and photos are saved to their account history.

---

## Tech Stack
| Layer | Technology |
|---|---|
| Backend | Flask 3.1, Python 3.12 |
| AI | OpenAI GPT-4o-mini (vision) |
| Database | SQLite via Flask-SQLAlchemy |
| Auth | Flask-Login + Flask-Bcrypt |
| Frontend | Vanilla JS, Jinja2 templates |
| Fonts | Google Fonts — Playfair Display + Inter |

---

## Project Structure
```
coffee/
├── app.py                  # All routes, models, AI scoring logic
├── requirements.txt
├── .env                    # OPENAI_API_KEY (never commit)
├── instance/
│   └── coffee.db           # SQLite database (auto-created)
├── static/
│   └── uploads/<user_id>/  # Uploaded photos stored per user
└── templates/
    ├── base.html           # Shared layout, nav, i18n JS system
    ├── index.html          # Upload + scoring page
    ├── login.html
    ├── register.html
    └── history.html        # Score history with expandable details
```

---

## Database Models
- **User** — id, username, email, password_hash, created_at
- **Score** — id, user_id, photo_filename, overall_score, pattern, summary, tip, feedback_json, created_at

Photos are stored on disk at `static/uploads/<user_id>/<uuid>.<ext>` and served directly by Flask.

---

## Scoring Perspectives
Each score request returns 6 perspectives, each with a numeric score (0–100) and text feedback:

1. **Symmetry** — balance and mirror-quality of the pattern
2. **Contrast** — difference between dark espresso and white milk
3. **Complexity** — intricacy and number of elements
4. **Execution** — overall technical skill and pour consistency
5. **Foam Quality** — milk texture, smoothness, absence of bubbles
6. **Definition** — sharpness and crispness of lines and edges

---

## Internationalisation (i18n)
- Language toggle button in the nav: **EN / 中文**
- Preference stored in `localStorage`, persists across page loads
- All UI labels translated via a `TRANSLATIONS` JS object in `base.html` using `data-i18n` attributes
- When scoring in 中文 mode, the `lang` field is sent with the form POST and the AI prompt instructs GPT to write all text fields in Simplified Chinese

---

## Design System
- **Theme**: Light warm coffee — cream/white backgrounds, warm brown text, amber/gold accents
- **CSS variables** defined in `base.html` `:root` for consistent theming
- Animated SVG score ring on results page
- Animated progress bars for each perspective
- Responsive 2-column grid for perspectives (single column on mobile)

---

## Running Locally
```bash
pip install -r requirements.txt
python app.py
# → http://127.0.0.1:5000
```

The SQLite database and `static/uploads/` folder are created automatically on first run.

---

## Environment Variables
| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | Required. OpenAI API key with vision access |
| `SECRET_KEY` | Flask session secret (defaults to dev value — change in production) |
