# Karnataka Heritage Archive

A simple editorial web application documenting heritage sites and historical essays across Karnataka. Built with Python, Flask, SQLite (`sqlite3`), Jinja templates, CSS, and vanilla JavaScript (`fetch`).

## How to Run

1. Open a terminal in this project folder and install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Seed the SQLite database (`heritage.db`) with Karnataka heritage places and sample articles:
   ```bash
   python seed.py
   ```
   *(Optional: run `python seed.py --reset` if you want to clear and re-seed the database.)*

3. Start the Flask server:
   ```bash
   python app.py
   ```

4. Open your browser at:
   ```
   http://127.0.0.1:5000
   ```

## Project Structure

- `app.py` — Flask app, SQLite helpers, validation, upload handling, page & JSON API routes
- `seed.py` — Populates `places` and `articles` tables with Karnataka entries (`# verify` marks facts to double-check)
- `requirements.txt` — Python dependency (`Flask`)
- `templates/` — Jinja templates sharing `base.html`
- `static/css/style.css` — Editorial typography, layout, and gentle CSS transitions
- `static/js/main.js` — Vanilla JS using `fetch` for filtering, search, and form submits
- `static/uploads/` — Stores uploaded `.jpg`, `.png`, and `.webp` images (up to 5 MB)
