# Karnataka Heritage Archive — Complete Code & HOD Viva Explanation

This document pairs every source file in the project with a clear architectural explanation designed for project review and HOD viva defense.

## System Architecture Summary

- **Pattern:** Server-rendered Jinja2 templates (`templates/base.html`) enhanced with Vanilla JS `fetch()` calls to Flask JSON endpoints (`/api/*`).

- **Persistence:** Server-side SQLite (`heritage.db`) via Python's built-in `sqlite3` (replaces client-only `localStorage`).

- **Media Handling:** Uploaded `.jpg`/`.png`/`.webp` files are validated by extension, size (<= 5 MB), and magic bytes, saved in `static/uploads/`, and referenced by relative file path in SQLite.

- **Security:** Parameterized SQL queries (`?`), server-side validation, Jinja2 auto-escaping, and DOM `.textContent` rendering in `main.js`.

---

## requirements.txt

**Purpose:** Declares Python package dependencies.

- Only `Flask>=3.0,<4.0` is required because `sqlite3`, `os`, and `uuid` are built into the Python standard library.
- Keeping dependencies minimal makes setup fast and avoids heavy frameworks.

### Source Code (`requirements.txt`)

```text
Flask>=3.0,<4.0
```

---

## app.py

**Purpose:** Core Flask web server, SQLite database layer, input validator, image upload handler, and HTML/JSON API routes.

**Key Parts Explained for Viva:**
1. **Database Initialization (`init_db`, `get_db_connection`)**: Creates two SQLite tables (`places` and `articles`) in `heritage.db` using Python's built-in `sqlite3`. Both tables include `approved INTEGER NOT NULL DEFAULT 1` so future admin moderation only requires toggling `0`/`1` without changing the schema.
2. **Template Helpers (`inject_template_helpers`, `split_paragraphs`)**: Exposes category/region/topic lists to Jinja and safely splits multi-line descriptions into `<p>` blocks without disabling HTML auto-escaping.
3. **Secure Image Uploads (`save_uploaded_image`, `detect_image_format`, `delete_old_upload`)**:
   - Restricts file extensions to `.jpg`, `.jpeg`, `.png`, and `.webp`.
   - Enforces a 5 MB limit via both `MAX_CONTENT_LENGTH` and byte reading.
   - Checks binary magic bytes (`\xff\xd8\xff` for JPEG, `\x89PNG...` for PNG, `RIFF....WEBP` for WEBP) so renamed HTML/script files are rejected.
   - Generates a random `uuid4` filename inside `static/uploads/` to prevent path traversal or collisions, and stores only the path string (`static/uploads/<name>`) in SQLite.
4. **Server-Side Validation (`validate_place_payload`, `validate_article_payload`)**: Trims whitespace, checks required fields and character lengths, and validates `region`, `category`, and `topic` against fixed allow-lists.
5. **SQL Injection Prevention (`query_places`, `query_articles`)**: Uses parameterized `?` placeholders in every SQLite query instead of string formatting.
6. **Hybrid Architecture (HTML Pages + JSON API)**:
   - Page routes (`/`, `/places`, `/places/<id>`, `/places/add`, `/articles`, `/articles/<id>`, `/articles/write`) render Jinja templates.
   - JSON endpoints (`/api/places`, `/api/articles`, plus `/api/places/<id>/image` and `/api/articles/<id>/image`) handle live search/filtering and asynchronous form/image uploads from `main.js`.

### Source Code (`app.py`)

```python
import os
import sqlite3
import uuid
from flask import (
    Flask,
    abort,
    jsonify,
    render_template,
    request,
    url_for,
)

# Paths and configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "heritage.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")

# Limit uploads to 5 MB and allow only jpg, png, webp
MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

ALLOWED_CATEGORIES = [
    "Temples & Architecture",
    "Palaces & Forts",
    "Monuments & Ruins",
    "Rock-Cut Caves",
    "Sacred & Monolithic Sites",
    "Natural & Living Heritage",
]

ALLOWED_REGIONS = [
    "North Karnataka",
    "Central Karnataka",
    "Malnad & Coastal",
    "Southern Karnataka",
]

ALLOWED_TOPICS = [
    "Architecture",
    "Dynasties & History",
    "Living Traditions",
    "Conservation",
    "Travel Notes",
]

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_IMAGE_BYTES
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def get_db_connection():
    """Open a SQLite connection with dictionary-style row access."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create the places and articles tables if they do not exist yet."""
    conn = get_db_connection()
    with conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS places (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                district TEXT NOT NULL,
                region TEXT NOT NULL,
                category TEXT NOT NULL,
                era TEXT NOT NULL,
                short_summary TEXT NOT NULL,
                description TEXT NOT NULL,
                highlights TEXT NOT NULL DEFAULT '',
                best_time TEXT NOT NULL DEFAULT '',
                image_path TEXT DEFAULT NULL,
                submitted_by TEXT NOT NULL DEFAULT 'Editorial Desk',
                approved INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                subtitle TEXT NOT NULL DEFAULT '',
                author TEXT NOT NULL,
                topic TEXT NOT NULL,
                related_place TEXT NOT NULL DEFAULT '',
                content TEXT NOT NULL,
                image_path TEXT DEFAULT NULL,
                approved INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
    conn.close()


# Ensure tables exist when the app starts
init_db()


def build_image_url(image_path):
    """Convert a stored 'static/uploads/...' path into a Flask static URL."""
    if not image_path:
        return None
    normalized = image_path.replace("\\", "/")
    if normalized.startswith("static/"):
        relative = normalized[len("static/") :]
        return url_for("static", filename=relative)
    return None


def row_to_place_dict(row):
    """Turn a SQLite place row into a JSON-friendly dictionary."""
    data = dict(row)
    data["image_url"] = build_image_url(data.get("image_path"))
    return data


def row_to_article_dict(row):
    """Turn a SQLite article row into a JSON-friendly dictionary."""
    data = dict(row)
    data["image_url"] = build_image_url(data.get("image_path"))
    return data


@app.context_processor
def inject_template_helpers():
    """Make shared options and image URL helper available to all templates."""
    return {
        "categories": ALLOWED_CATEGORIES,
        "regions": ALLOWED_REGIONS,
        "topics": ALLOWED_TOPICS,
        "image_url_for": build_image_url,
    }


@app.template_filter("paragraphs")
def split_paragraphs(text):
    """Split multi-line text into clean non-empty paragraphs for safe rendering."""
    if not text:
        return []
    return [line.strip() for line in str(text).splitlines() if line.strip()]


def detect_image_format(header_bytes):
    """Verify actual file bytes so renamed non-image files are rejected."""
    if header_bytes.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if header_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(header_bytes) >= 12 and header_bytes[:4] == b"RIFF" and header_bytes[8:12] == b"WEBP":
        return "webp"
    return None


def save_uploaded_image(file_storage):
    """Validate and save an uploaded jpg, png, or webp image into static/uploads/."""
    if not file_storage or not file_storage.filename:
        return None, None

    filename = file_storage.filename.strip()
    if "." not in filename:
        return None, "Image file must have a .jpg, .png, or .webp extension."

    ext = filename.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return None, "Only JPG, PNG, and WEBP images are allowed."

    # Read file data and check size limit
    file_bytes = file_storage.read(MAX_IMAGE_BYTES + 1)
    if len(file_bytes) == 0:
        return None, "The uploaded image file is empty."
    if len(file_bytes) > MAX_IMAGE_BYTES:
        return None, "Image file is too large. Maximum allowed size is 5 MB."

    detected = detect_image_format(file_bytes[:16])
    if not detected:
        return None, "Invalid image content. Please upload a real JPG, PNG, or WEBP file."

    # Store with a generated filename to prevent path traversal or name collisions
    safe_name = f"{uuid.uuid4().hex}.{detected}"
    disk_path = os.path.join(UPLOAD_FOLDER, safe_name)
    with open(disk_path, "wb") as out_file:
        out_file.write(file_bytes)

    # Store only the relative file path in the database
    return f"static/uploads/{safe_name}", None


def delete_old_upload(image_path):
    """Safely remove an older uploaded file inside static/uploads/ when replaced."""
    if not image_path:
        return
    normalized = image_path.replace("\\", "/")
    if not normalized.startswith("static/uploads/"):
        return
    filename = normalized[len("static/uploads/") :]
    if not filename or "/" in filename or "\\" in filename:
        return
    target = os.path.join(UPLOAD_FOLDER, filename)
    if os.path.isfile(target):
        os.remove(target)


def validate_length(value, label, min_len, max_len, required=True):
    """Validate text length after trimming whitespace."""
    cleaned = (value or "").strip()
    if not cleaned:
        if required:
            return None, f"{label} is required."
        return "", None
    if len(cleaned) < min_len:
        return None, f"{label} must be at least {min_len} characters."
    if len(cleaned) > max_len:
        return None, f"{label} must be {max_len} characters or fewer."
    return cleaned, None


def validate_place_payload(form_data):
    """Validate all place fields submitted by the client."""
    cleaned = {}
    checks = [
        ("name", "Place name", 2, 120, True),
        ("district", "District", 2, 80, True),
        ("era", "Era or dynasty", 2, 100, True),
        ("short_summary", "Short summary", 10, 260, True),
        ("description", "Full description", 20, 5000, True),
        ("highlights", "Architectural highlights", 0, 400, False),
        ("best_time", "Best time to visit", 0, 120, False),
        ("submitted_by", "Submitted by", 0, 80, False),
    ]

    for field, label, min_len, max_len, required in checks:
        val, err = validate_length(form_data.get(field), label, min_len, max_len, required)
        if err:
            return None, err
        cleaned[field] = val

    if not cleaned["submitted_by"]:
        cleaned["submitted_by"] = "Community Contributor"

    region = (form_data.get("region") or "").strip()
    if region not in ALLOWED_REGIONS:
        return None, "Please select a valid Karnataka region."
    cleaned["region"] = region

    category = (form_data.get("category") or "").strip()
    if category not in ALLOWED_CATEGORIES:
        return None, "Please select a valid heritage category."
    cleaned["category"] = category

    return cleaned, None


def validate_article_payload(form_data):
    """Validate all article fields submitted by the client."""
    cleaned = {}
    checks = [
        ("title", "Article title", 4, 160, True),
        ("subtitle", "Subtitle", 0, 240, False),
        ("author", "Author name", 2, 80, True),
        ("related_place", "Related place", 0, 120, False),
        ("content", "Article content", 50, 15000, True),
    ]

    for field, label, min_len, max_len, required in checks:
        val, err = validate_length(form_data.get(field), label, min_len, max_len, required)
        if err:
            return None, err
        cleaned[field] = val

    topic = (form_data.get("topic") or "").strip()
    if topic not in ALLOWED_TOPICS:
        return None, "Please select a valid article topic."
    cleaned["topic"] = topic

    return cleaned, None


def query_places(search_query="", category="", region=""):
    """Fetch approved places matching optional search text, category, and region."""
    sql = "SELECT * FROM places WHERE approved = 1"
    params = []

    if search_query:
        like_term = f"%{search_query}%"
        sql += (
            " AND (name LIKE ? OR district LIKE ? OR era LIKE ? "
            "OR short_summary LIKE ? OR description LIKE ?)"
        )
        params.extend([like_term] * 5)

    if category:
        sql += " AND category = ?"
        params.append(category)

    if region:
        sql += " AND region = ?"
        params.append(region)

    sql += " ORDER BY id DESC"

    conn = get_db_connection()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [row_to_place_dict(row) for row in rows]


def query_articles(search_query="", topic=""):
    """Fetch approved articles matching optional search text and topic."""
    sql = "SELECT * FROM articles WHERE approved = 1"
    params = []

    if search_query:
        like_term = f"%{search_query}%"
        sql += (
            " AND (title LIKE ? OR subtitle LIKE ? OR author LIKE ? "
            "OR related_place LIKE ? OR content LIKE ?)"
        )
        params.extend([like_term] * 5)

    if topic:
        sql += " AND topic = ?"
        params.append(topic)

    sql += " ORDER BY id DESC"

    conn = get_db_connection()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [row_to_article_dict(row) for row in rows]


# ---------------------------------------------------------------------------
# HTML Page Routes (Jinja templates)
# ---------------------------------------------------------------------------


@app.route("/")
def home():
    """Render the editorial home page with featured places and latest articles."""
    conn = get_db_connection()
    featured_places = conn.execute(
        "SELECT * FROM places WHERE approved = 1 ORDER BY id ASC LIMIT 6"
    ).fetchall()
    latest_articles = conn.execute(
        "SELECT * FROM articles WHERE approved = 1 ORDER BY id DESC LIMIT 3"
    ).fetchall()
    place_count = conn.execute(
        "SELECT COUNT(*) FROM places WHERE approved = 1"
    ).fetchone()[0]
    article_count = conn.execute(
        "SELECT COUNT(*) FROM articles WHERE approved = 1"
    ).fetchone()[0]
    conn.close()

    return render_template(
        "index.html",
        featured_places=[row_to_place_dict(r) for r in featured_places],
        latest_articles=[row_to_article_dict(r) for r in latest_articles],
        place_count=place_count,
        article_count=article_count,
    )


@app.route("/places")
def places_page():
    """Render the heritage places directory with initial server-side filtering."""
    q = (request.args.get("q") or "").strip()
    category = (request.args.get("category") or "").strip()
    region = (request.args.get("region") or "").strip()

    places = query_places(search_query=q, category=category, region=region)
    return render_template(
        "places.html",
        places=places,
        active_query=q,
        active_category=category,
        active_region=region,
    )


@app.route("/places/<int:place_id>")
def place_detail_page(place_id):
    """Render the full editorial page for a single heritage place."""
    conn = get_db_connection()
    row = conn.execute(
        "SELECT * FROM places WHERE id = ? AND approved = 1", (place_id,)
    ).fetchone()
    if not row:
        conn.close()
        abort(404)

    place = row_to_place_dict(row)
    # Find articles that mention this place name
    first_word = place["name"].split("(")[0].strip()
    related_rows = conn.execute(
        """
        SELECT * FROM articles
        WHERE approved = 1 AND (related_place LIKE ? OR content LIKE ?)
        ORDER BY id DESC LIMIT 3
        """,
        (f"%{first_word}%", f"%{first_word}%"),
    ).fetchall()
    conn.close()

    return render_template(
        "place_detail.html",
        place=place,
        related_articles=[row_to_article_dict(r) for r in related_rows],
    )


@app.route("/places/add")
def add_place_page():
    """Render the form to submit a new heritage place."""
    return render_template("add_place.html")


@app.route("/articles")
def articles_page():
    """Render the editorial journal listing all approved articles."""
    q = (request.args.get("q") or "").strip()
    topic = (request.args.get("topic") or "").strip()
    articles = query_articles(search_query=q, topic=topic)
    return render_template(
        "articles.html",
        articles=articles,
        active_query=q,
        active_topic=topic,
    )


@app.route("/articles/<int:article_id>")
def article_detail_page(article_id):
    """Render the reading view for a single article."""
    conn = get_db_connection()
    row = conn.execute(
        "SELECT * FROM articles WHERE id = ? AND approved = 1", (article_id,)
    ).fetchone()
    conn.close()
    if not row:
        abort(404)
    return render_template("article_detail.html", article=row_to_article_dict(row))


@app.route("/articles/write")
def write_article_page():
    """Render the form to write and publish a new editorial article."""
    return render_template("write_article.html")


# ---------------------------------------------------------------------------
# JSON API Routes (used by vanilla JS fetch)
# ---------------------------------------------------------------------------


@app.route("/api/places", methods=["GET"])
def api_list_places():
    """Return approved places filtered by query, category, and region."""
    q = (request.args.get("q") or "").strip()
    category = (request.args.get("category") or "").strip()
    region = (request.args.get("region") or "").strip()
    places = query_places(search_query=q, category=category, region=region)
    return jsonify({"places": places, "count": len(places)})


@app.route("/api/places/<int:place_id>", methods=["GET"])
def api_get_place(place_id):
    """Return a single approved place as JSON."""
    conn = get_db_connection()
    row = conn.execute(
        "SELECT * FROM places WHERE id = ? AND approved = 1", (place_id,)
    ).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Place not found."}), 404
    return jsonify({"place": row_to_place_dict(row)})


@app.route("/api/places", methods=["POST"])
def api_create_place():
    """Validate and save a new place (plus optional image) to SQLite."""
    payload = request.get_json(silent=True) if request.is_json else request.form
    if payload is None:
        return jsonify({"error": "Invalid request payload."}), 400

    cleaned, err = validate_place_payload(payload)
    if err:
        return jsonify({"error": err}), 400

    image_path, img_err = save_uploaded_image(request.files.get("image"))
    if img_err:
        return jsonify({"error": img_err}), 400

    conn = get_db_connection()
    with conn:
        cursor = conn.execute(
            """
            INSERT INTO places (
                name, district, region, category, era,
                short_summary, description, highlights, best_time,
                image_path, submitted_by, approved
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                cleaned["name"],
                cleaned["district"],
                cleaned["region"],
                cleaned["category"],
                cleaned["era"],
                cleaned["short_summary"],
                cleaned["description"],
                cleaned["highlights"],
                cleaned["best_time"],
                image_path,
                cleaned["submitted_by"],
            ),
        )
        new_id = cursor.lastrowid
    row = conn.execute("SELECT * FROM places WHERE id = ?", (new_id,)).fetchone()
    conn.close()

    return (
        jsonify(
            {
                "message": "Heritage place saved successfully.",
                "place": row_to_place_dict(row),
            }
        ),
        201,
    )


@app.route("/api/articles", methods=["GET"])
def api_list_articles():
    """Return approved articles filtered by query and topic."""
    q = (request.args.get("q") or "").strip()
    topic = (request.args.get("topic") or "").strip()
    articles = query_articles(search_query=q, topic=topic)
    return jsonify({"articles": articles, "count": len(articles)})


@app.route("/api/articles/<int:article_id>", methods=["GET"])
def api_get_article(article_id):
    """Return a single approved article as JSON."""
    conn = get_db_connection()
    row = conn.execute(
        "SELECT * FROM articles WHERE id = ? AND approved = 1", (article_id,)
    ).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Article not found."}), 404
    return jsonify({"article": row_to_article_dict(row)})


@app.route("/api/articles", methods=["POST"])
def api_create_article():
    """Validate and save a new article (plus optional cover image) to SQLite."""
    payload = request.get_json(silent=True) if request.is_json else request.form
    if payload is None:
        return jsonify({"error": "Invalid request payload."}), 400

    cleaned, err = validate_article_payload(payload)
    if err:
        return jsonify({"error": err}), 400

    image_path, img_err = save_uploaded_image(request.files.get("image"))
    if img_err:
        return jsonify({"error": img_err}), 400

    conn = get_db_connection()
    with conn:
        cursor = conn.execute(
            """
            INSERT INTO articles (
                title, subtitle, author, topic, related_place,
                content, image_path, approved
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                cleaned["title"],
                cleaned["subtitle"],
                cleaned["author"],
                cleaned["topic"],
                cleaned["related_place"],
                cleaned["content"],
                image_path,
            ),
        )
        new_id = cursor.lastrowid
    row = conn.execute("SELECT * FROM articles WHERE id = ?", (new_id,)).fetchone()
    conn.close()

    return (
        jsonify(
            {
                "message": "Article published successfully.",
                "article": row_to_article_dict(row),
            }
        ),
        201,
    )


@app.route("/api/places/<int:place_id>/image", methods=["POST"])
def api_update_place_image(place_id):
    """Upload or replace the photograph for an existing heritage place."""
    conn = get_db_connection()
    existing = conn.execute(
        "SELECT * FROM places WHERE id = ? AND approved = 1", (place_id,)
    ).fetchone()
    if not existing:
        conn.close()
        return jsonify({"error": "Place not found."}), 404

    file_storage = request.files.get("image")
    if not file_storage or not (file_storage.filename or "").strip():
        conn.close()
        return jsonify({"error": "Please select a JPG, PNG, or WEBP image."}), 400

    image_path, img_err = save_uploaded_image(file_storage)
    if img_err:
        conn.close()
        return jsonify({"error": img_err}), 400

    old_path = existing["image_path"]
    with conn:
        conn.execute(
            "UPDATE places SET image_path = ? WHERE id = ?",
            (image_path, place_id),
        )
    updated = conn.execute("SELECT * FROM places WHERE id = ?", (place_id,)).fetchone()
    conn.close()

    delete_old_upload(old_path)
    return jsonify(
        {
            "message": "Place photo updated successfully.",
            "place": row_to_place_dict(updated),
        }
    )


@app.route("/api/articles/<int:article_id>/image", methods=["POST"])
def api_update_article_image(article_id):
    """Upload or replace the cover image for an existing article."""
    conn = get_db_connection()
    existing = conn.execute(
        "SELECT * FROM articles WHERE id = ? AND approved = 1", (article_id,)
    ).fetchone()
    if not existing:
        conn.close()
        return jsonify({"error": "Article not found."}), 404

    file_storage = request.files.get("image")
    if not file_storage or not (file_storage.filename or "").strip():
        conn.close()
        return jsonify({"error": "Please select a JPG, PNG, or WEBP image."}), 400

    image_path, img_err = save_uploaded_image(file_storage)
    if img_err:
        conn.close()
        return jsonify({"error": img_err}), 400

    old_path = existing["image_path"]
    with conn:
        conn.execute(
            "UPDATE articles SET image_path = ? WHERE id = ?",
            (image_path, article_id),
        )
    updated = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
    conn.close()

    delete_old_upload(old_path)
    return jsonify(
        {
            "message": "Article cover image updated successfully.",
            "article": row_to_article_dict(updated),
        }
    )


# ---------------------------------------------------------------------------
# Error Handlers
# ---------------------------------------------------------------------------


@app.errorhandler(404)
def handle_not_found(_error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Resource not found."}), 404
    return render_template("404.html"), 404


@app.errorhandler(413)
def handle_file_too_large(_error):
    return jsonify({"error": "Uploaded image is too large. Maximum size is 5 MB."}), 413


if __name__ == "__main__":
    app.run(debug=True, port=5000)
```

---

## seed.py

**Purpose:** Populates `heritage.db` with 9 real Karnataka heritage sites and 2 sample editorial essays.

**Key Design Choices:**
- Imports `init_db` and `get_db_connection` directly from `app.py` so table definitions are never duplicated.
- Idempotent by default: checks if each place `name` or article `title` already exists before inserting, so running `python seed.py` twice does not create duplicates and preserves user-uploaded images.
- Supports `python seed.py --reset`, which clears both tables and resets `sqlite_sequence` so IDs restart cleanly from `1`.
- Specific historical dates, UNESCO years, and dimensions include `# verify` comments so facts can be checked against official records.

### Source Code (`seed.py`)

```python
import sys
from app import get_db_connection, init_db

# 9 real heritage places across Karnataka.
# Specific dates, heights, or counts marked "# verify" should be double-checked
# against official ASI / Karnataka Tourism records before final publication.
SEED_PLACES = [
    {
        "name": "Group of Monuments at Hampi",
        "district": "Vijayanagara",
        "region": "North Karnataka",
        "category": "Monuments & Ruins",
        "era": "Vijayanagara Empire (14th–16th century)",
        "short_summary": "Granite boulder landscapes and stone temples along the Tungabhadra River, once the capital of the Vijayanagara Empire.",
        "description": (
            "Set amidst dramatic granite boulders and riverside groves on the banks of the Tungabhadra River, "
            "Hampi served as the sprawling capital of the Vijayanagara Empire from the fourteenth to the sixteenth century.\n"
            "The site encompasses sacred temple complexes such as the Virupaksha Temple and the Vittala Temple—renowned for its stone chariot "
            "and carved musical pillars—alongside royal enclosures including the Lotus Mahal, Queen's Bath, and Elephant Stables.\n"
            "Recognized as a UNESCO World Heritage Site, Hampi preserves civic waterworks, bazaars, and monumental Dravidian architecture."
        ),  # verify: UNESCO World Heritage inscription year (commonly cited as 1986)
        "highlights": "Virupaksha Temple, Vittala Temple Stone Chariot, Lotus Mahal, Elephant Stables",
        "best_time": "October to February",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Group of Monuments at Pattadakal",
        "district": "Bagalkot",
        "region": "North Karnataka",
        "category": "Temples & Architecture",
        "era": "Badami Chalukya Dynasty (7th–8th century)",
        "short_summary": "A UNESCO-listed temple complex on the Malaprabha River uniting northern Nagara and southern Dravida architectural styles.",
        "description": (
            "Located along the Malaprabha River in northern Karnataka, Pattadakal was a major ceremonial centre of the Badami Chalukya dynasty.\n"
            "Builders here experimented side by side with Nagara curvilinear towers and Dravida stepped pyramidal vimanas, creating a rare textbook "
            "of early Indian temple architecture within a single enclosure.\n"
            "Notable shrines include the Virupaksha Temple—built during the reign of Vikramaditya II—and the adjacent Mallikarjuna and Papanatha temples."
        ),  # verify: UNESCO World Heritage inscription year (commonly cited as 1987) and exact patron queen names
        "highlights": "Virupaksha Temple, Mallikarjuna Temple, Papanatha Temple, Nagara-Dravida fusion towers",
        "best_time": "October to March",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Badami Cave Temples",
        "district": "Bagalkot",
        "region": "North Karnataka",
        "category": "Rock-Cut Caves",
        "era": "Badami Chalukya Dynasty (6th–7th century)",
        "short_summary": "Four sandstone rock-cut cave temples carved into a cliff overlooking Agastya Lake in the early Chalukya capital of Vatapi.",
        "description": (
            "Carved directly into the red sandstone cliffs of ancient Vatapi (modern Badami), these four rock-cut cave temples overlook the stepped banks of Agastya Lake.\n"
            "Three caves are dedicated to Hindu traditions—featuring reliefs of Shiva, Vishnu, and Narasimha—while the fourth is a Jain cave featuring carvings of Tirthankaras.\n"
            "Stepped stone pathways connect the cliffside caves with hilltop fort walls and the Bhootanatha temples reflected in the water below."
        ),  # verify: exact completion date of Cave 3 inscription (commonly cited as 578 CE)
        "highlights": "Four cliffside rock-cut caves, Agastya Lake, Bhootanatha Temple group",
        "best_time": "October to February",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Chennakeshava Temple, Belur",
        "district": "Hassan",
        "region": "Southern Karnataka",
        "category": "Temples & Architecture",
        "era": "Hoysala Empire (12th century)",
        "short_summary": "A 12th-century Hoysala soapstone temple celebrated for its star-shaped platform, lathe-turned pillars, and bracket sculptures.",
        "description": (
            "Standing on the banks of the Yagachi River in Hassan district, the Chennakeshava Temple at Belur was commissioned under Hoysala king Vishnuvardhana.\n"
            "Constructed from dark chloritic schist (soapstone), the temple rests on a raised star-shaped jagati platform designed for open-air circumambulation.\n"
            "Inside and out, artisans carved intricate madanika (bracket) figures, perforated stone screens, and polished pillars that showcase the maturity of Hoysala craftsmanship."
        ),  # verify: commissioning year (commonly cited as 1117 CE) and UNESCO listing year (2023)
        "highlights": "Stellate jagati platform, Madanika bracket figures, Narasimha pillar, Gravity pillar in courtyard",
        "best_time": "October to March",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Hoysaleswara Temple, Halebidu",
        "district": "Hassan",
        "region": "Southern Karnataka",
        "category": "Temples & Architecture",
        "era": "Hoysala Empire (12th century)",
        "short_summary": "A twin-shrined Shiva temple in the former Hoysala capital of Dwarasamudra, wrapped in continuous narrative stone friezes.",
        "description": (
            "Built in Halebidu—historically Dwarasamudra, the royal capital of the Hoysala Empire—the Hoysaleswara Temple features two interconnected sanctums dedicated to Shiva.\n"
            "Its outer walls are encircled by horizontal bands of soapstone sculpture depicting elephants, lions, scrollwork, and scenes from Indian epics.\n"
            "Twin Nandi pavilions face the eastern entrances, preserving monumental monolithic bulls carved with fine ornamental detail."
        ),  # verify: construction span (~1121–1160 CE) and UNESCO listing year (2023)
        "highlights": "Twin Shiva shrines, continuous narrative wall friezes, twin Nandi mandapas",
        "best_time": "October to March",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Shravanabelagola",
        "district": "Hassan",
        "region": "Southern Karnataka",
        "category": "Sacred & Monolithic Sites",
        "era": "Western Ganga Dynasty (10th century)",
        "short_summary": "A major Jain pilgrimage town framed by Chandragiri and Vindhyagiri hills, crowned by the monolithic statue of Bahubali.",
        "description": (
            "Nestled between the granite hills of Chandragiri and Vindhyagiri, Shravanabelagola has been one of southern India's foremost centres of Jain learning for over a millennium.\n"
            "Atop Vindhyagiri Hill stands the monolithic granite statue of Gommateshwara (Bahubali), commissioned by the Western Ganga minister and commander Chavundaraya.\n"
            "Every twelve years, devotees gather at the hilltop enclosure for the Mahamastakabhisheka ceremony."
        ),  # verify: exact installation year (~981 CE), statue height (~57 ft / 17.5 m), and step count to Vindhyagiri
        "highlights": "Monolithic Gommateshwara statue, Vindhyagiri stone steps, Chandragiri basadis",
        "best_time": "October to February",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Mysuru Palace (Amba Vilas)",
        "district": "Mysuru",
        "region": "Southern Karnataka",
        "category": "Palaces & Forts",
        "era": "Wadiyar Dynasty (rebuilt early 20th century)",
        "short_summary": "The ceremonial seat of the Wadiyar dynasty, blending Indo-Saracenic domes, stained-glass halls, and carved teakwood doors.",
        "description": (
            "Located at the heart of Mysuru, Amba Vilas Palace served as the official residence of the Wadiyar rulers of the Kingdom of Mysore.\n"
            "After an older wooden structure was damaged by fire in the late nineteenth century, the present stone palace was designed in the Indo-Saracenic style by architect Henry Irwin.\n"
            "Its interiors feature the pillared Durbar Hall, the octagonal Kalyana Mantapa with stained-glass ceilings, and silver-plated ceremonial doors."
        ),  # verify: rebuild years (commonly cited as 1897–1912)
        "highlights": "Kalyana Mantapa stained glass, Durbar Hall, Dasara illumination, Palace Armory",
        "best_time": "September to February (especially during Mysuru Dasara)",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Gol Gumbaz",
        "district": "Vijayapura",
        "region": "North Karnataka",
        "category": "Monuments & Ruins",
        "era": "Adil Shahi Dynasty (17th century)",
        "short_summary": "The 17th-century mausoleum of Mohammed Adil Shah in Vijayapura, famed for its vast unsupported dome and Whispering Gallery.",
        "description": (
            "Rising above the plains of Vijayapura (formerly Bijapur), Gol Gumbaz is the monumental mausoleum of Sultan Mohammed Adil Shah of the Adil Shahi dynasty.\n"
            "Its dark basalt cube is anchored by four seven-storeyed octagonal corner towers and crowned by a massive hemispherical dome built without central pillars.\n"
            "Inside the base of the dome runs the circular Whispering Gallery, where even faint footsteps and soft whispers carry clearly across the vast chamber."
        ),  # verify: completion year (~1656 CE) and exact external dome diameter (~44 m)
        "highlights": "Central unsupported dome, Whispering Gallery acoustics, octagonal corner towers",
        "best_time": "November to February",
        "submitted_by": "Editorial Desk",
    },
    {
        "name": "Chitradurga Fort",
        "district": "Chitradurga",
        "region": "Central Karnataka",
        "category": "Palaces & Forts",
        "era": "Nayakas of Chitradurga (17th–18th century)",
        "short_summary": "A sprawling granite hill fortress with seven concentric defensive walls, rock-cut reservoirs, and steep stone bastions.",
        "description": (
            "Known locally as Yelu Suttina Kote—the fort of seven circles—Chitradurga Fort winds across boulder-strewn granite hills in central Karnataka.\n"
            "Expanded primarily by the Nayakas of Chitradurga and later strengthened in the eighteenth century, the fortress combines natural rock formations with defensive stone gateways and watchtowers.\n"
            "Engineers linked the hillside slopes with rainwater harvesting tanks so the garrison could withstand prolonged sieges, remembered today alongside the story of Onake Obavva."
        ),  # verify: total number of gateways, temples, and interconnected water tanks within the fort
        "highlights": "Seven concentric ramparts, Onake Obavva's passage, Hidimbeshwara Temple, rock-cut water tanks",
        "best_time": "October to February",
        "submitted_by": "Editorial Desk",
    },
]

# 2 sample editorial articles
SEED_ARTICLES = [
    {
        "title": "Carved in Soapstone: How the Hoysalas Changed Temple Architecture",
        "subtitle": "From star-shaped platforms to fine jewelry-like stone reliefs across Belur and Halebidu.",
        "author": "Heritage Editorial Desk",
        "topic": "Architecture",
        "related_place": "Chennakeshava Temple, Belur & Hoysaleswara Temple, Halebidu",
        "content": (
            "Travellers arriving in Hassan district often notice an immediate shift in stone colour and texture compared to the granite ruins of Hampi or the red sandstone cliffs of Badami. "
            "Between the eleventh and fourteenth centuries, Hoysala builders turned to chloritic schist—commonly called soapstone—quarried locally across southern Karnataka.\n"
            "Because soapstone is relatively soft when freshly quarried and hardens over time upon exposure to air, sculptors could carve deep undercuts, delicate garlands, and finely turned pillars that resemble metalwork or ivory carving.\n"
            "Equally distinctive is the Hoysala ground plan. Rather than placing shrines at ground level, architects elevated the temple onto a broad, star-shaped platform called a jagati. "
            "The jagati follows the zig-zag outline of the sanctum walls, creating an open stone terrace where visitors walk around the monument while viewing the horizontal narrative friezes at eye level.\n"
            "At Belur and Halebidu, these friezes read like stone manuscripts: rows of marching elephants at the base represent strength, followed by mythical makaras, scrollwork, and scenes from classical epics."
        ),  # verify: exact century span for peak Hoysala temple construction (commonly cited as 11th–14th century)
    },
    {
        "title": "Along the Malaprabha: Badami, Aihole, and Pattadakal",
        "subtitle": "How one river valley in northern Karnataka became an open-air laboratory for Indian temple design.",
        "author": "Heritage Editorial Desk",
        "topic": "Dynasties & History",
        "related_place": "Pattadakal & Badami Cave Temples",
        "content": (
            "Follow the Malaprabha River across Bagalkot district and three settlements appear within a short journey of one another: Badami, Aihole, and Pattadakal. "
            "Together, they trace how early Chalukya architects moved from excavating cliffs to assembling free-standing stone temples.\n"
            "At Badami, rock-cut cave temples carved into towering sandstone bluffs show how builders adapted timber-hall layouts directly into living rock, framing deep pillared verandas with bold mythological reliefs.\n"
            "Downriver at Pattadakal, structural sandstone architecture reached a celebratory synthesis. Royal patrons invited master builders versed in both the northern Nagara idiom and the southern Dravida tradition, "
            "allowing curved shikharas and tiered vimanas to stand side by side within the same sacred compound.\n"
            "Reading these three sites together reveals not a single fixed style, but centuries of dialogue between regional guilds, local stone, and royal patronage."
        ),  # verify: travel distances and exact chronological ordering of individual shrines in Aihole vs Pattadakal
    },
]


def seed_database(reset=False):
    """Populate SQLite with verified Karnataka places and sample articles."""
    init_db()
    conn = get_db_connection()

    with conn:
        if reset:
            conn.execute("DELETE FROM places")
            conn.execute("DELETE FROM articles")
            conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('places', 'articles')")

        places_added = 0
        for place in SEED_PLACES:
            existing = conn.execute(
                "SELECT id FROM places WHERE name = ?", (place["name"],)
            ).fetchone()
            if existing:
                continue
            conn.execute(
                """
                INSERT INTO places (
                    name, district, region, category, era,
                    short_summary, description, highlights, best_time,
                    image_path, submitted_by, approved
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, 1)
                """,
                (
                    place["name"],
                    place["district"],
                    place["region"],
                    place["category"],
                    place["era"],
                    place["short_summary"],
                    place["description"],
                    place["highlights"],
                    place["best_time"],
                    place["submitted_by"],
                ),
            )
            places_added += 1

        articles_added = 0
        for article in SEED_ARTICLES:
            existing = conn.execute(
                "SELECT id FROM articles WHERE title = ?", (article["title"],)
            ).fetchone()
            if existing:
                continue
            conn.execute(
                """
                INSERT INTO articles (
                    title, subtitle, author, topic, related_place,
                    content, image_path, approved
                )
                VALUES (?, ?, ?, ?, ?, ?, NULL, 1)
                """,
                (
                    article["title"],
                    article["subtitle"],
                    article["author"],
                    article["topic"],
                    article["related_place"],
                    article["content"],
                ),
            )
            articles_added += 1

    conn.close()
    print(f"Seed complete: added {places_added} places and {articles_added} articles.")


if __name__ == "__main__":
    should_reset = "--reset" in sys.argv
    seed_database(reset=should_reset)
```

---

## templates/base.html

**Purpose:** Master Jinja layout template implementing the DRY (Don't Repeat Yourself) principle.

- Defines the shared masthead navigation bar, active link highlighting via `request.endpoint`, `<main>` content block (`{% block content %}`), shared footer, and static CSS/JS links.
- Every page template extends `base.html`, so navigation and footer edits happen in one single place.

### Source Code (`templates/base.html`)

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Karnataka Heritage Archive{% endblock %}</title>
    <link rel="stylesheet" href="{{ url_for('static', filename='css/style.css') }}">
</head>
<body>
    <header class="site-header">
        <div class="container header-inner">
            <div class="brand-block">
                <a href="{{ url_for('home') }}" class="brand-title">Karnataka Heritage</a>
                <span class="brand-subtitle">Architectural &amp; Cultural Archive</span>
            </div>

            <nav class="site-nav" aria-label="Primary navigation">
                <a href="{{ url_for('home') }}" class="nav-link {% if request.endpoint == 'home' %}is-active{% endif %}">Home</a>
                <a href="{{ url_for('places_page') }}" class="nav-link {% if request.endpoint in ['places_page', 'place_detail_page'] %}is-active{% endif %}">Places</a>
                <a href="{{ url_for('articles_page') }}" class="nav-link {% if request.endpoint in ['articles_page', 'article_detail_page'] %}is-active{% endif %}">Journal</a>
                <a href="{{ url_for('add_place_page') }}" class="nav-link {% if request.endpoint == 'add_place_page' %}is-active{% endif %}">Add Place</a>
                <a href="{{ url_for('write_article_page') }}" class="nav-link nav-cta {% if request.endpoint == 'write_article_page' %}is-active{% endif %}">Write Article</a>
            </nav>
        </div>
    </header>

    <main class="site-main fade-in">
        {% block content %}{% endblock %}
    </main>

    <footer class="site-footer">
        <div class="container footer-inner">
            <div class="footer-col">
                <p class="footer-brand">Karnataka Heritage Archive</p>
                <p class="footer-note">
                    An editorial index documenting temples, hill forts, rock-cut caves, and living traditions across Karnataka.
                </p>
            </div>
            <div class="footer-links">
                <a href="{{ url_for('places_page') }}">Explore Places</a>
                <a href="{{ url_for('articles_page') }}">Read Journal</a>
                <a href="{{ url_for('add_place_page') }}">Contribute a Site</a>
                <a href="{{ url_for('write_article_page') }}">Submit an Article</a>
            </div>
        </div>
    </footer>

    <script src="{{ url_for('static', filename='js/main.js') }}"></script>
</body>
</html>
```

---

## templates/index.html

**Purpose:** Editorial home page introducing the Karnataka Heritage Archive.

- Displays an asymmetrical hero grid with dynamic database counts (`place_count`, `article_count`) and region quick-links.
- Renders up to 6 featured heritage places and the 3 latest journal articles directly from SQLite.

### Source Code (`templates/index.html`)

```html
{% extends "base.html" %}

{% block title %}Karnataka Heritage Archive — Monuments, Temples &amp; Stories{% endblock %}

{% block content %}
<section class="hero-section">
    <div class="container hero-grid">
        <div class="hero-copy">
            <p class="eyebrow">Curated Field Guide &amp; Journal</p>
            <h1 class="hero-title">Stone, river valleys, and living memory across Karnataka.</h1>
            <p class="hero-lead">
                Explore rock-cut Chalukya caves, soapstone Hoysala shrines, granite hill forts, and royal palaces—alongside essays written by contributors and historians.
            </p>
            <div class="hero-actions">
                <a href="{{ url_for('places_page') }}" class="btn btn-primary">Explore Heritage Places</a>
                <a href="{{ url_for('articles_page') }}" class="btn btn-secondary">Read the Journal</a>
            </div>
        </div>

        <aside class="hero-ledger" aria-label="Archive summary">
            <div class="ledger-header">Archive Index</div>
            <div class="ledger-stats">
                <div class="stat-item">
                    <span class="stat-number">{{ place_count }}</span>
                    <span class="stat-label">Documented Places</span>
                </div>
                <div class="stat-item">
                    <span class="stat-number">{{ article_count }}</span>
                    <span class="stat-label">Editorial Essays</span>
                </div>
            </div>
            <div class="ledger-divider"></div>
            <p class="ledger-heading">Browse by Region</p>
            <ul class="region-list">
                {% for reg in regions %}
                <li>
                    <a href="{{ url_for('places_page', region=reg) }}" class="region-link">
                        <span>{{ reg }}</span>
                        <span aria-hidden="true">&rarr;</span>
                    </a>
                </li>
                {% endfor %}
            </ul>
        </aside>
    </div>
</section>

<section class="section-block">
    <div class="container">
        <div class="section-header">
            <div>
                <p class="eyebrow">01 / Selected Sites</p>
                <h2 class="section-title">Featured Heritage Places</h2>
            </div>
            <a href="{{ url_for('places_page') }}" class="text-link">View all places &rarr;</a>
        </div>

        {% if featured_places %}
        <div class="card-grid">
            {% for place in featured_places %}
            <article class="heritage-card">
                <a href="{{ url_for('place_detail_page', place_id=place.id) }}" class="card-link-wrap">
                    {% if place.image_url %}
                    <div class="card-media">
                        <img src="{{ place.image_url }}" alt="{{ place.name }}" loading="lazy">
                    </div>
                    {% else %}
                    <div class="card-plate">
                        <span class="plate-region">{{ place.region }}</span>
                        <span class="plate-district">{{ place.district }} District</span>
                    </div>
                    {% endif %}
                    <div class="card-body">
                        <div class="card-meta">
                            <span class="meta-tag">{{ place.category }}</span>
                            <span class="meta-sep">&middot;</span>
                            <span class="meta-district">{{ place.district }}</span>
                        </div>
                        <h3 class="card-title">{{ place.name }}</h3>
                        <p class="card-era">{{ place.era }}</p>
                        <p class="card-summary">{{ place.short_summary }}</p>
                    </div>
                </a>
            </article>
            {% endfor %}
        </div>
        {% else %}
        <div class="empty-state">
            <p>No heritage places are in the archive yet. Run <code>seed.py</code> or add a new place.</p>
        </div>
        {% endif %}
    </div>
</section>

<section class="section-block section-tinted">
    <div class="container">
        <div class="section-header">
            <div>
                <p class="eyebrow">02 / Editorial</p>
                <h2 class="section-title">From the Heritage Journal</h2>
            </div>
            <a href="{{ url_for('articles_page') }}" class="text-link">All articles &rarr;</a>
        </div>

        {% if latest_articles %}
        <div class="article-list">
            {% for article in latest_articles %}
            <article class="article-row">
                <div class="article-row-meta">
                    <span class="meta-tag">{{ article.topic }}</span>
                    <span class="article-author">By {{ article.author }}</span>
                </div>
                <div class="article-row-main">
                    <h3 class="article-row-title">
                        <a href="{{ url_for('article_detail_page', article_id=article.id) }}">{{ article.title }}</a>
                    </h3>
                    {% if article.subtitle %}
                    <p class="article-row-subtitle">{{ article.subtitle }}</p>
                    {% endif %}
                </div>
                <div class="article-row-action">
                    <a href="{{ url_for('article_detail_page', article_id=article.id) }}" class="text-link">Read essay &rarr;</a>
                </div>
            </article>
            {% endfor %}
        </div>
        {% else %}
        <div class="empty-state">
            <p>No journal articles have been published yet.</p>
        </div>
        {% endif %}
    </div>
</section>
{% endblock %}
```

---

## templates/places.html

**Purpose:** Searchable and filterable directory of Karnataka heritage places.

- Renders initial results server-side via Jinja (so the page works immediately on load and supports bookmarkable `?q=&category=&region=` URLs).
- Connects `#places-filter-form` inputs to `main.js`, which calls `GET /api/places` via `fetch()` for instant updates without reloading the page.

### Source Code (`templates/places.html`)

```html
{% extends "base.html" %}

{% block title %}Heritage Places — Karnataka Heritage Archive{% endblock %}

{% block content %}
<section class="page-intro">
    <div class="container">
        <p class="eyebrow">Directory</p>
        <div class="intro-row">
            <div>
                <h1 class="page-title">Heritage Places of Karnataka</h1>
                <p class="page-lead">Search by monument name, district, or dynasty, and filter across architectural traditions and regions.</p>
            </div>
            <a href="{{ url_for('add_place_page') }}" class="btn btn-primary">+ Add Heritage Place</a>
        </div>
    </div>
</section>

<section class="section-block">
    <div class="container">
        <form id="places-filter-form" class="filter-bar" method="get" action="{{ url_for('places_page') }}">
            <div class="filter-group filter-search">
                <label for="place-search" class="filter-label">Search</label>
                <input
                    type="search"
                    id="place-search"
                    name="q"
                    value="{{ active_query }}"
                    placeholder="e.g. Hampi, Badami, Hoysala, Hassan..."
                    autocomplete="off"
                >
            </div>

            <div class="filter-group">
                <label for="place-category" class="filter-label">Category</label>
                <select id="place-category" name="category">
                    <option value="">All Categories</option>
                    {% for cat in categories %}
                    <option value="{{ cat }}" {% if active_category == cat %}selected{% endif %}>{{ cat }}</option>
                    {% endfor %}
                </select>
            </div>

            <div class="filter-group">
                <label for="place-region" class="filter-label">Region</label>
                <select id="place-region" name="region">
                    <option value="">All Regions</option>
                    {% for reg in regions %}
                    <option value="{{ reg }}" {% if active_region == reg %}selected{% endif %}>{{ reg }}</option>
                    {% endfor %}
                </select>
            </div>

            <div class="filter-actions">
                <button type="button" id="places-reset-btn" class="btn btn-secondary">Reset</button>
            </div>
        </form>

        <div class="results-bar">
            <p id="places-count" class="results-count">
                Showing {{ places|length }} heritage {% if places|length == 1 %}place{% else %}places{% endif %}
            </p>
        </div>

        <div id="places-grid" class="card-grid">
            {% for place in places %}
            <article class="heritage-card">
                <a href="{{ url_for('place_detail_page', place_id=place.id) }}" class="card-link-wrap">
                    {% if place.image_url %}
                    <div class="card-media">
                        <img src="{{ place.image_url }}" alt="{{ place.name }}" loading="lazy">
                    </div>
                    {% else %}
                    <div class="card-plate">
                        <span class="plate-region">{{ place.region }}</span>
                        <span class="plate-district">{{ place.district }} District</span>
                    </div>
                    {% endif %}
                    <div class="card-body">
                        <div class="card-meta">
                            <span class="meta-tag">{{ place.category }}</span>
                            <span class="meta-sep">&middot;</span>
                            <span class="meta-district">{{ place.district }}</span>
                        </div>
                        <h2 class="card-title">{{ place.name }}</h2>
                        <p class="card-era">{{ place.era }}</p>
                        <p class="card-summary">{{ place.short_summary }}</p>
                    </div>
                </a>
            </article>
            {% endfor %}
        </div>

        <div id="places-empty" class="empty-state {% if places %}is-hidden{% endif %}">
            <p>No heritage places match your current search or filters.</p>
        </div>
    </div>
</section>
{% endblock %}
```

---

## templates/place_detail.html

**Purpose:** Full monument dossier page (`/places/<id>`).

- Shows either the uploaded photograph or an editorial archival plate when no photo has been uploaded yet.
- Displays structured site metadata (District, Region, Era, Key Highlights, Best Time to Visit, Documented By) and automatically links related journal articles.
- Includes an **Add / Update Place Photo** upload card (`#place-photo-form`) in the sidebar so users can attach or replace photos for any existing seeded site.

### Source Code (`templates/place_detail.html`)

```html
{% extends "base.html" %}

{% block title %}{{ place.name }} — Karnataka Heritage Archive{% endblock %}

{% block content %}
<article class="detail-page">
    <div class="container">
        <nav class="breadcrumb" aria-label="Breadcrumb">
            <a href="{{ url_for('home') }}">Home</a>
            <span aria-hidden="true">/</span>
            <a href="{{ url_for('places_page') }}">Places</a>
            <span aria-hidden="true">/</span>
            <span>{{ place.name }}</span>
        </nav>

        <header class="detail-header">
            <div class="detail-meta-row">
                <span class="meta-tag">{{ place.category }}</span>
                <span class="meta-sep">&middot;</span>
                <span>{{ place.region }}</span>
                <span class="meta-sep">&middot;</span>
                <span>{{ place.district }} District</span>
            </div>
            <h1 class="detail-title">{{ place.name }}</h1>
            <p class="detail-lead">{{ place.short_summary }}</p>
        </header>

        <div class="detail-layout">
            <div class="detail-main">
                <div id="place-media-container">
                    {% if place.image_url %}
                    <figure class="detail-figure">
                        <img src="{{ place.image_url }}" alt="{{ place.name }}">
                    </figure>
                    {% else %}
                    <div class="detail-plate">
                        <p class="plate-eyebrow">Archival Site Record</p>
                        <p class="plate-heading">{{ place.name }}</p>
                        <p class="plate-sub">{{ place.district }} District &middot; {{ place.era }}</p>
                    </div>
                    {% endif %}
                </div>

                <div class="prose-body">
                    {% for para in place.description | paragraphs %}
                    <p>{{ para }}</p>
                    {% endfor %}
                </div>

                {% if related_articles %}
                <section class="related-section">
                    <h2 class="related-heading">Related Journal Essays</h2>
                    <div class="related-list">
                        {% for art in related_articles %}
                        <a href="{{ url_for('article_detail_page', article_id=art.id) }}" class="related-card">
                            <span class="meta-tag">{{ art.topic }}</span>
                            <h3>{{ art.title }}</h3>
                            {% if art.subtitle %}
                            <p>{{ art.subtitle }}</p>
                            {% endif %}
                        </a>
                        {% endfor %}
                    </div>
                </section>
                {% endif %}
            </div>

            <aside class="detail-sidebar" aria-label="Site facts">
                <div class="facts-box">
                    <h2 class="facts-title">Site Dossier</h2>
                    <dl class="facts-list">
                        <div class="fact-item">
                            <dt>District</dt>
                            <dd>{{ place.district }}</dd>
                        </div>
                        <div class="fact-item">
                            <dt>Region</dt>
                            <dd>{{ place.region }}</dd>
                        </div>
                        <div class="fact-item">
                            <dt>Era / Dynasty</dt>
                            <dd>{{ place.era }}</dd>
                        </div>
                        {% if place.highlights %}
                        <div class="fact-item">
                            <dt>Key Highlights</dt>
                            <dd>{{ place.highlights }}</dd>
                        </div>
                        {% endif %}
                        {% if place.best_time %}
                        <div class="fact-item">
                            <dt>Best Time to Visit</dt>
                            <dd>{{ place.best_time }}</dd>
                        </div>
                        {% endif %}
                        <div class="fact-item">
                            <dt>Documented By</dt>
                            <dd>{{ place.submitted_by }}</dd>
                        </div>
                    </dl>
                    <a href="{{ url_for('places_page') }}" class="btn btn-secondary btn-full">&larr; Back to Directory</a>
                </div>

                <div class="upload-box">
                    <h2 id="place-photo-heading" class="facts-title">
                        {% if place.image_url %}Update Place Photo{% else %}Add Place Photo{% endif %}
                    </h2>
                    <p class="upload-note">Upload a photograph for this site (JPG, PNG, or WEBP, up to 5 MB).</p>
                    <form
                        id="place-photo-form"
                        class="upload-form"
                        data-endpoint="{{ url_for('api_update_place_image', place_id=place.id) }}"
                        data-alt="{{ place.name }}"
                        enctype="multipart/form-data"
                        novalidate
                    >
                        <div id="place-photo-status" class="form-status is-hidden" role="alert"></div>
                        <div class="form-field">
                            <label for="update-place-image">Select Image</label>
                            <input type="file" id="update-place-image" name="image" accept=".jpg,.jpeg,.png,.webp" required>
                        </div>
                        <button type="submit" id="place-photo-btn" class="btn btn-primary btn-full">Upload Photo</button>
                    </form>
                </div>
            </aside>
        </div>
    </div>
</article>
{% endblock %}
```

---

## templates/add_place.html

**Purpose:** Contribution form to add a new Karnataka heritage place.

- Collects structured fields plus an optional `.jpg`/`.png`/`.webp` photograph.
- Submits asynchronously using `FormData` and `fetch('/api/places', { method: 'POST' })` rather than `localStorage`.

### Source Code (`templates/add_place.html`)

```html
{% extends "base.html" %}

{% block title %}Add Heritage Place — Karnataka Heritage Archive{% endblock %}

{% block content %}
<section class="page-intro">
    <div class="container narrow-container">
        <p class="eyebrow">Contribute</p>
        <h1 class="page-title">Document a Karnataka Heritage Place</h1>
        <p class="page-lead">
            Submit a monument, temple, hill fort, or historic site to the SQLite archive. All entries are validated on the server before being saved.
        </p>
    </div>
</section>

<section class="section-block">
    <div class="container narrow-container">
        <form id="add-place-form" class="editorial-form" enctype="multipart/form-data" novalidate>
            <div id="place-form-status" class="form-status is-hidden" role="alert"></div>

            <div class="form-grid-2">
                <div class="form-field">
                    <label for="place-name">Place Name <span class="required">*</span></label>
                    <input type="text" id="place-name" name="name" required maxlength="120" placeholder="e.g. Somnathpur Keshava Temple">
                </div>

                <div class="form-field">
                    <label for="place-district">District <span class="required">*</span></label>
                    <input type="text" id="place-district" name="district" required maxlength="80" placeholder="e.g. Mysuru">
                </div>
            </div>

            <div class="form-grid-2">
                <div class="form-field">
                    <label for="place-region">Region <span class="required">*</span></label>
                    <select id="place-region" name="region" required>
                        <option value="">Select a region</option>
                        {% for reg in regions %}
                        <option value="{{ reg }}">{{ reg }}</option>
                        {% endfor %}
                    </select>
                </div>

                <div class="form-field">
                    <label for="place-category">Category <span class="required">*</span></label>
                    <select id="place-category" name="category" required>
                        <option value="">Select a category</option>
                        {% for cat in categories %}
                        <option value="{{ cat }}">{{ cat }}</option>
                        {% endfor %}
                    </select>
                </div>
            </div>

            <div class="form-grid-2">
                <div class="form-field">
                    <label for="place-era">Era or Dynasty <span class="required">*</span></label>
                    <input type="text" id="place-era" name="era" required maxlength="100" placeholder="e.g. Hoysala Empire (13th century)">
                </div>

                <div class="form-field">
                    <label for="place-best-time">Best Time to Visit</label>
                    <input type="text" id="place-best-time" name="best_time" maxlength="120" placeholder="e.g. October to February">
                </div>
            </div>

            <div class="form-field">
                <label for="place-summary">Short Summary <span class="required">*</span></label>
                <input type="text" id="place-summary" name="short_summary" required maxlength="260" placeholder="One or two concise sentences shown on directory cards (10–260 characters).">
            </div>

            <div class="form-field">
                <label for="place-description">Full Historical &amp; Architectural Description <span class="required">*</span></label>
                <textarea id="place-description" name="description" rows="6" required maxlength="5000" placeholder="Describe the monument's history, materials, layout, and significance. Separate paragraphs with blank lines."></textarea>
            </div>

            <div class="form-grid-2">
                <div class="form-field">
                    <label for="place-highlights">Key Highlights</label>
                    <input type="text" id="place-highlights" name="highlights" maxlength="400" placeholder="e.g. Trikuta shrines, soapstone ceiling domes">
                </div>

                <div class="form-field">
                    <label for="place-submitted-by">Your Name</label>
                    <input type="text" id="place-submitted-by" name="submitted_by" maxlength="80" placeholder="Optional (defaults to Community Contributor)">
                </div>
            </div>

            <div class="form-field">
                <label for="place-image">Photograph (Optional)</label>
                <input type="file" id="place-image" name="image" accept=".jpg,.jpeg,.png,.webp">
                <p class="field-hint">Allowed formats: JPG, PNG, or WEBP. Maximum file size: 5 MB.</p>
            </div>

            <div class="form-actions">
                <button type="submit" id="place-submit-btn" class="btn btn-primary">Save Heritage Place</button>
                <a href="{{ url_for('places_page') }}" class="btn btn-secondary">Cancel</a>
            </div>
        </form>
    </div>
</section>
{% endblock %}
```

---

## templates/articles.html

**Purpose:** Editorial Journal directory listing essays and field notes.

- Supports live keyword search and topic filtering via `GET /api/articles`.

### Source Code (`templates/articles.html`)

```html
{% extends "base.html" %}

{% block title %}Heritage Journal — Karnataka Heritage Archive{% endblock %}

{% block content %}
<section class="page-intro">
    <div class="container">
        <p class="eyebrow">Editorial Journal</p>
        <div class="intro-row">
            <div>
                <h1 class="page-title">Essays &amp; Field Notes</h1>
                <p class="page-lead">Long-form writing on Karnataka's stonecraft, regional dynasties, conservation, and living cultural traditions.</p>
            </div>
            <a href="{{ url_for('write_article_page') }}" class="btn btn-primary">+ Write Article</a>
        </div>
    </div>
</section>

<section class="section-block">
    <div class="container">
        <form id="articles-filter-form" class="filter-bar filter-bar-articles" method="get" action="{{ url_for('articles_page') }}">
            <div class="filter-group filter-search">
                <label for="article-search" class="filter-label">Search Journal</label>
                <input
                    type="search"
                    id="article-search"
                    name="q"
                    value="{{ active_query }}"
                    placeholder="Search title, author, place, or keyword..."
                    autocomplete="off"
                >
            </div>

            <div class="filter-group">
                <label for="article-topic" class="filter-label">Topic</label>
                <select id="article-topic" name="topic">
                    <option value="">All Topics</option>
                    {% for t in topics %}
                    <option value="{{ t }}" {% if active_topic == t %}selected{% endif %}>{{ t }}</option>
                    {% endfor %}
                </select>
            </div>

            <div class="filter-actions">
                <button type="button" id="articles-reset-btn" class="btn btn-secondary">Reset</button>
            </div>
        </form>

        <div class="results-bar">
            <p id="articles-count" class="results-count">
                Showing {{ articles|length }} {% if articles|length == 1 %}article{% else %}articles{% endif %}
            </p>
        </div>

        <div id="articles-grid" class="journal-grid">
            {% for article in articles %}
            <article class="journal-card">
                <a href="{{ url_for('article_detail_page', article_id=article.id) }}" class="card-link-wrap">
                    {% if article.image_url %}
                    <div class="card-media">
                        <img src="{{ article.image_url }}" alt="{{ article.title }}" loading="lazy">
                    </div>
                    {% endif %}
                    <div class="card-body">
                        <div class="card-meta">
                            <span class="meta-tag">{{ article.topic }}</span>
                            <span class="meta-sep">&middot;</span>
                            <span>{{ article.author }}</span>
                        </div>
                        <h2 class="card-title">{{ article.title }}</h2>
                        {% if article.subtitle %}
                        <p class="card-summary">{{ article.subtitle }}</p>
                        {% endif %}
                        {% if article.related_place %}
                        <p class="card-related">Site focus: {{ article.related_place }}</p>
                        {% endif %}
                    </div>
                </a>
            </article>
            {% endfor %}
        </div>

        <div id="articles-empty" class="empty-state {% if articles %}is-hidden{% endif %}">
            <p>No journal articles match your current search or topic.</p>
        </div>
    </div>
</section>
{% endblock %}
```

---

## templates/article_detail.html

**Purpose:** Long-form reading view for essays.

- Renders safe auto-escaped paragraphs with editorial drop-cap styling (`68ch` measure) and includes an inline **Add / Update Cover Image** uploader (`#article-photo-form`).

### Source Code (`templates/article_detail.html`)

```html
{% extends "base.html" %}

{% block title %}{{ article.title }} — Karnataka Heritage Journal{% endblock %}

{% block content %}
<article class="detail-page">
    <div class="container narrow-container">
        <nav class="breadcrumb" aria-label="Breadcrumb">
            <a href="{{ url_for('home') }}">Home</a>
            <span aria-hidden="true">/</span>
            <a href="{{ url_for('articles_page') }}">Journal</a>
            <span aria-hidden="true">/</span>
            <span>{{ article.topic }}</span>
        </nav>

        <header class="article-header">
            <div class="detail-meta-row">
                <span class="meta-tag">{{ article.topic }}</span>
                <span class="meta-sep">&middot;</span>
                <span>By {{ article.author }}</span>
                {% if article.related_place %}
                <span class="meta-sep">&middot;</span>
                <span>{{ article.related_place }}</span>
                {% endif %}
            </div>
            <h1 class="article-title">{{ article.title }}</h1>
            {% if article.subtitle %}
            <p class="article-subtitle">{{ article.subtitle }}</p>
            {% endif %}
        </header>

        <div id="article-media-container">
            {% if article.image_url %}
            <figure class="detail-figure">
                <img src="{{ article.image_url }}" alt="{{ article.title }}">
            </figure>
            {% endif %}
        </div>

        <div class="prose-body article-prose">
            {% for para in article.content | paragraphs %}
            <p>{{ para }}</p>
            {% endfor %}
        </div>

        <section class="upload-box article-upload-box">
            <h2 id="article-photo-heading" class="facts-title">
                {% if article.image_url %}Update Cover Image{% else %}Add Cover Image{% endif %}
            </h2>
            <p class="upload-note">Attach or replace the cover image for this essay (JPG, PNG, or WEBP, up to 5 MB).</p>
            <form
                id="article-photo-form"
                class="upload-form upload-form-inline"
                data-endpoint="{{ url_for('api_update_article_image', article_id=article.id) }}"
                data-alt="{{ article.title }}"
                enctype="multipart/form-data"
                novalidate
            >
                <div id="article-photo-status" class="form-status is-hidden" role="alert"></div>
                <div class="upload-inline-row">
                    <input type="file" id="update-article-image" name="image" accept=".jpg,.jpeg,.png,.webp" required>
                    <button type="submit" id="article-photo-btn" class="btn btn-primary">Upload Image</button>
                </div>
            </form>
        </section>

        <footer class="article-footer">
            <a href="{{ url_for('articles_page') }}" class="btn btn-secondary">&larr; Back to Journal</a>
            <a href="{{ url_for('write_article_page') }}" class="text-link">Write a response or new essay &rarr;</a>
        </footer>
    </div>
</article>
{% endblock %}
```

---

## templates/write_article.html

**Purpose:** Editorial submission form to publish new essays to SQLite via `POST /api/articles`.

### Source Code (`templates/write_article.html`)

```html
{% extends "base.html" %}

{% block title %}Write Article — Karnataka Heritage Journal{% endblock %}

{% block content %}
<section class="page-intro">
    <div class="container narrow-container">
        <p class="eyebrow">Journal Submission</p>
        <h1 class="page-title">Write a Heritage Article</h1>
        <p class="page-lead">
            Share essays on Karnataka's temples, regional history, conservation notes, or field observations. Published articles are stored directly in SQLite.
        </p>
    </div>
</section>

<section class="section-block">
    <div class="container narrow-container">
        <form id="write-article-form" class="editorial-form" enctype="multipart/form-data" novalidate>
            <div id="article-form-status" class="form-status is-hidden" role="alert"></div>

            <div class="form-field">
                <label for="article-title">Article Title <span class="required">*</span></label>
                <input type="text" id="article-title" name="title" required maxlength="160" placeholder="e.g. Stepwells and Water Architecture of North Karnataka">
            </div>

            <div class="form-field">
                <label for="article-subtitle">Subtitle or Deck</label>
                <input type="text" id="article-subtitle" name="subtitle" maxlength="240" placeholder="A brief one-line editorial summary for readers.">
            </div>

            <div class="form-grid-2">
                <div class="form-field">
                    <label for="article-author">Author Name <span class="required">*</span></label>
                    <input type="text" id="article-author" name="author" required maxlength="80" placeholder="Your name">
                </div>

                <div class="form-field">
                    <label for="article-topic">Topic <span class="required">*</span></label>
                    <select id="article-topic" name="topic" required>
                        <option value="">Select a topic</option>
                        {% for t in topics %}
                        <option value="{{ t }}">{{ t }}</option>
                        {% endfor %}
                    </select>
                </div>
            </div>

            <div class="form-field">
                <label for="article-related-place">Related Heritage Place (Optional)</label>
                <input type="text" id="article-related-place" name="related_place" maxlength="120" placeholder="e.g. Hampi, Badami, or Belur">
            </div>

            <div class="form-field">
                <label for="article-content">Article Body <span class="required">*</span></label>
                <textarea id="article-content" name="content" rows="10" required maxlength="15000" placeholder="Write your essay here (minimum 50 characters). Separate paragraphs with line breaks."></textarea>
            </div>

            <div class="form-field">
                <label for="article-image">Cover Image (Optional)</label>
                <input type="file" id="article-image" name="image" accept=".jpg,.jpeg,.png,.webp">
                <p class="field-hint">Allowed formats: JPG, PNG, or WEBP. Maximum file size: 5 MB.</p>
            </div>

            <div class="form-actions">
                <button type="submit" id="article-submit-btn" class="btn btn-primary">Publish Article</button>
                <a href="{{ url_for('articles_page') }}" class="btn btn-secondary">Cancel</a>
            </div>
        </form>
    </div>
</section>
{% endblock %}
```

---

## templates/404.html

**Purpose:** Friendly fallback page returned for non-existent place or article IDs.

### Source Code (`templates/404.html`)

```html
{% extends "base.html" %}

{% block title %}Page Not Found — Karnataka Heritage Archive{% endblock %}

{% block content %}
<section class="section-block">
    <div class="container narrow-container">
        <div class="empty-state">
            <p class="eyebrow">404</p>
            <h1 class="page-title">Entry Not Found</h1>
            <p class="page-lead">The heritage site or journal essay you requested could not be found in the archive.</p>
            <div class="hero-actions" style="justify-content: center; margin-top: 1.5rem;">
                <a href="{{ url_for('home') }}" class="btn btn-primary">Return Home</a>
                <a href="{{ url_for('places_page') }}" class="btn btn-secondary">Browse Places</a>
            </div>
        </div>
    </div>
</section>
{% endblock %}
```

---

## static/css/style.css

**Purpose:** Editorial visual design, typography, responsive grids, subtle heritage color gradients, and gentle CSS transitions.

**Key Highlights:**
- **Heritage Color Gradients**: Uses CSS custom properties (`--grad-header`, `--grad-hero`, `--grad-intro`, `--grad-tinted`, `--grad-plate`, `--grad-card-warm`, `--grad-terracotta`, `--grad-accent-bar`) inspired by Badami sandstone, Mysore sandalwood, and terracotta while keeping high contrast for readability.
- **Editorial Typography**: Combines serif display headings (`Georgia`, `Palatino Linotype`) with clean system sans-serif UI labels and a `68ch` reading measure.
- **Lightweight Animations**: Uses only `softFadeIn` (280ms), underline hover transforms, and `240ms ease` transitions—no 3D, WebGL, canvas, or scroll-jacking.

### Source Code (`static/css/style.css`)

```css
/* Karnataka Heritage Archive — Editorial Stylesheet */

:root {
    --bg-cream: #faf7f2;
    --bg-tinted: #f3ede2;
    --bg-card: #ffffff;
    --bg-plate: #ebe3d5;
    --ink-primary: #1f1d1a;
    --ink-secondary: #595248;
    --ink-muted: #7a7267;
    --accent-terracotta: #9e472a;
    --accent-terracotta-dark: #7d361e;
    --accent-ochre: #b58b4b;
    --border-hairline: #ddd4c6;
    --border-strong: #c6baa6;
    --error-bg: #fdf1ef;
    --error-ink: #8f2d22;
    --success-bg: #eff7f1;
    --success-ink: #225c35;

    --font-serif: "Georgia", "Palatino Linotype", "Book Antiqua", serif;
    --font-sans: system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    --transition-gentle: 240ms ease;
    --max-width: 1120px;

    /* Heritage-inspired subtle gradients */
    --grad-header: linear-gradient(180deg, #fdfbf7 0%, #f8f2e8 100%);
    --grad-hero: linear-gradient(135deg, #fcf9f4 0%, #f4ebdc 55%, #ecdec8 100%);
    --grad-intro: linear-gradient(125deg, #f7f0e4 0%, #ece0cd 100%);
    --grad-tinted: linear-gradient(180deg, #f5efe4 0%, #efe6d7 100%);
    --grad-plate: linear-gradient(135deg, #f0e5d4 0%, #e4d0b4 55%, #d8bc95 100%);
    --grad-card-warm: linear-gradient(180deg, #ffffff 0%, #faf6ef 100%);
    --grad-terracotta: linear-gradient(135deg, #b25231 0%, #943f22 100%);
    --grad-terracotta-hover: linear-gradient(135deg, #9b4325 0%, #7b3118 100%);
    --grad-accent-bar: linear-gradient(90deg, #c59b57 0%, #9e472a 55%, #7d361e 100%);
}

*,
*::before,
*::after {
    box-sizing: border-box;
}

html {
    font-size: 16px;
    background-color: var(--bg-cream);
    color: var(--ink-primary);
}

body {
    margin: 0;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    font-family: var(--font-sans);
    line-height: 1.65;
    -webkit-font-smoothing: antialiased;
}

img {
    max-width: 100%;
    display: block;
}

a {
    color: inherit;
    text-decoration: none;
}

.container {
    width: 100%;
    max-width: var(--max-width);
    margin: 0 auto;
    padding: 0 1.5rem;
}

.narrow-container {
    max-width: 780px;
}

.is-hidden {
    display: none !important;
}

/* Soft fade-in animation (250ms) */
@keyframes softFadeIn {
    from {
        opacity: 0;
        transform: translateY(4px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

.fade-in {
    animation: softFadeIn 280ms ease-out;
}

/* Header & Navigation */
.site-header {
    background: var(--grad-header);
    border-top: 4px solid transparent;
    border-image: var(--grad-accent-bar) 1;
    border-bottom: 1px solid var(--border-hairline);
}

.header-inner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1.5rem;
    padding-top: 1.25rem;
    padding-bottom: 1.25rem;
    flex-wrap: wrap;
}

.brand-block {
    display: flex;
    flex-direction: column;
}

.brand-title {
    font-family: var(--font-serif);
    font-size: 1.45rem;
    font-weight: 700;
    letter-spacing: -0.01em;
    color: var(--ink-primary);
}

.brand-subtitle {
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.14em;
    color: var(--ink-muted);
}

.site-nav {
    display: flex;
    align-items: center;
    gap: 1.5rem;
    flex-wrap: wrap;
}

.nav-link {
    position: relative;
    font-size: 0.94rem;
    font-weight: 500;
    color: var(--ink-secondary);
    padding: 0.25rem 0;
    transition: color var(--transition-gentle);
}

.nav-link::after {
    content: "";
    position: absolute;
    left: 0;
    bottom: 0;
    width: 100%;
    height: 1.5px;
    background-color: var(--accent-terracotta);
    transform: scaleX(0);
    transform-origin: left;
    transition: transform var(--transition-gentle);
}

.nav-link:hover,
.nav-link.is-active {
    color: var(--ink-primary);
}

.nav-link:hover::after,
.nav-link.is-active::after {
    transform: scaleX(1);
}

.nav-cta {
    padding: 0.42rem 0.9rem;
    border: 1px solid var(--border-strong);
    border-radius: 3px;
    transition: background-color var(--transition-gentle), border-color var(--transition-gentle), color var(--transition-gentle);
}

.nav-cta::after {
    display: none;
}

.nav-cta:hover,
.nav-cta.is-active {
    background-color: var(--ink-primary);
    border-color: var(--ink-primary);
    color: var(--bg-cream);
}

.site-main {
    flex: 1;
}

/* Typography & Shared Elements */
.eyebrow {
    margin: 0 0 0.55rem;
    font-size: 0.76rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.14em;
    color: var(--accent-terracotta);
}

.hero-title,
.page-title,
.section-title,
.detail-title,
.article-title {
    font-family: var(--font-serif);
    font-weight: 700;
    color: var(--ink-primary);
    line-height: 1.18;
    margin: 0;
}

.text-link {
    font-size: 0.94rem;
    font-weight: 600;
    color: var(--accent-terracotta);
    border-bottom: 1px solid transparent;
    padding-bottom: 2px;
    transition: border-color var(--transition-gentle), color var(--transition-gentle);
}

.text-link:hover {
    color: var(--accent-terracotta-dark);
    border-bottom-color: var(--accent-terracotta-dark);
}

/* Buttons */
.btn {
    display: inline-block;
    font-family: var(--font-sans);
    font-size: 0.92rem;
    font-weight: 600;
    padding: 0.68rem 1.25rem;
    border-radius: 3px;
    border: 1px solid transparent;
    cursor: pointer;
    text-align: center;
    transition: background-color var(--transition-gentle), border-color var(--transition-gentle), color var(--transition-gentle);
}

.btn-primary {
    background: var(--grad-terracotta);
    color: #ffffff;
    box-shadow: 0 2px 8px rgba(148, 63, 34, 0.18);
}

.btn-primary:hover {
    background: var(--grad-terracotta-hover);
    box-shadow: 0 4px 12px rgba(123, 49, 24, 0.24);
}

.btn-primary:disabled {
    opacity: 0.65;
    cursor: not-allowed;
}

.btn-secondary {
    background-color: transparent;
    color: var(--ink-primary);
    border-color: var(--border-strong);
}

.btn-secondary:hover {
    background-color: var(--bg-tinted);
    border-color: var(--ink-primary);
}

.btn-full {
    width: 100%;
    margin-top: 1.25rem;
}

/* Hero Section */
.hero-section {
    padding: 3.75rem 0 3.5rem;
    background: var(--grad-hero);
    border-bottom: 1px solid var(--border-hairline);
}

.hero-grid {
    display: grid;
    grid-template-columns: 1.45fr 1fr;
    gap: 3rem;
    align-items: start;
}

.hero-title {
    font-size: clamp(2.1rem, 4vw, 3.15rem);
    letter-spacing: -0.015em;
    margin-bottom: 1.2rem;
}

.hero-lead {
    font-size: 1.08rem;
    color: var(--ink-secondary);
    max-width: 56ch;
    margin: 0 0 1.8rem;
}

.hero-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.85rem;
}

.hero-ledger {
    background: var(--grad-card-warm);
    border: 1px solid var(--border-hairline);
    border-top: 3px solid transparent;
    border-image: var(--grad-accent-bar) 1;
    padding: 1.5rem;
    box-shadow: 0 6px 20px rgba(31, 29, 26, 0.05);
}

.ledger-header {
    font-family: var(--font-serif);
    font-size: 1.05rem;
    font-weight: 700;
    margin-bottom: 1rem;
}

.ledger-stats {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 1rem;
}

.stat-item {
    display: flex;
    flex-direction: column;
}

.stat-number {
    font-family: var(--font-serif);
    font-size: 2rem;
    font-weight: 700;
    line-height: 1.1;
    color: var(--accent-terracotta);
}

.stat-label {
    font-size: 0.82rem;
    color: var(--ink-muted);
    margin-top: 0.25rem;
}

.ledger-divider {
    height: 1px;
    background-color: var(--border-hairline);
    margin: 1.25rem 0;
}

.ledger-heading {
    margin: 0 0 0.65rem;
    font-size: 0.78rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--ink-muted);
}

.region-list {
    list-style: none;
    margin: 0;
    padding: 0;
}

.region-list li + li {
    border-top: 1px solid var(--border-hairline);
}

.region-link {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.55rem 0;
    font-size: 0.94rem;
    color: var(--ink-secondary);
    transition: color var(--transition-gentle), padding-left var(--transition-gentle);
}

.region-link:hover {
    color: var(--accent-terracotta);
    padding-left: 0.25rem;
}

/* Sections & Page Intro */
.page-intro {
    padding: 2.75rem 0 2.25rem;
    border-bottom: 1px solid var(--border-hairline);
    background: var(--grad-intro);
}

.intro-row {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 1.5rem;
    flex-wrap: wrap;
}

.page-title {
    font-size: clamp(1.75rem, 3.2vw, 2.5rem);
    margin-bottom: 0.6rem;
}

.page-lead {
    margin: 0;
    color: var(--ink-secondary);
    max-width: 60ch;
}

.section-block {
    padding: 3.25rem 0;
}

.section-tinted {
    background: var(--grad-tinted);
    border-top: 1px solid var(--border-hairline);
}

.section-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 1rem;
    margin-bottom: 2rem;
    padding-bottom: 1rem;
    border-bottom: 1px solid var(--border-hairline);
    flex-wrap: wrap;
}

.section-title {
    font-size: 1.65rem;
}

/* Cards Grid */
.card-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 1.5rem;
}

.journal-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 1.5rem;
}

.heritage-card,
.journal-card {
    background-color: var(--bg-card);
    border: 1px solid var(--border-hairline);
    display: flex;
    flex-direction: column;
    transition: border-color var(--transition-gentle), box-shadow var(--transition-gentle);
    animation: softFadeIn 260ms ease-out;
}

.heritage-card:hover,
.journal-card:hover {
    border-color: var(--border-strong);
    box-shadow: 0 8px 24px rgba(31, 29, 26, 0.06);
}

.card-link-wrap {
    display: flex;
    flex-direction: column;
    height: 100%;
}

.card-media {
    aspect-ratio: 16 / 10;
    overflow: hidden;
    background-color: var(--bg-plate);
    border-bottom: 1px solid var(--border-hairline);
}

.card-media img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    transition: opacity var(--transition-gentle);
}

.card-plate {
    padding: 1.35rem 1.35rem 1.1rem;
    background: var(--grad-plate);
    border-bottom: 1px solid var(--border-hairline);
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 0.75rem;
}

.plate-region {
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--accent-terracotta);
}

.plate-district {
    font-family: var(--font-serif);
    font-size: 0.88rem;
    color: var(--ink-secondary);
}

.card-body {
    padding: 1.35rem;
    display: flex;
    flex-direction: column;
    flex: 1;
}

.card-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
    font-size: 0.78rem;
    color: var(--ink-muted);
    margin-bottom: 0.55rem;
}

.meta-tag {
    font-weight: 600;
    color: var(--accent-terracotta);
}

.meta-sep {
    color: var(--border-strong);
}

.card-title {
    font-family: var(--font-serif);
    font-size: 1.24rem;
    font-weight: 700;
    line-height: 1.3;
    margin: 0 0 0.35rem;
    color: var(--ink-primary);
    transition: color var(--transition-gentle);
}

.heritage-card:hover .card-title,
.journal-card:hover .card-title {
    color: var(--accent-terracotta);
}

.card-era {
    font-size: 0.84rem;
    font-style: italic;
    color: var(--ink-muted);
    margin: 0 0 0.75rem;
}

.card-summary {
    font-size: 0.94rem;
    color: var(--ink-secondary);
    margin: 0;
}

.card-related {
    margin: 0.9rem 0 0;
    padding-top: 0.75rem;
    border-top: 1px solid var(--border-hairline);
    font-size: 0.82rem;
    color: var(--ink-muted);
}

/* Home Article List */
.article-list {
    display: flex;
    flex-direction: column;
    background-color: var(--bg-card);
    border: 1px solid var(--border-hairline);
}

.article-row {
    display: grid;
    grid-template-columns: 180px 1fr auto;
    gap: 1.5rem;
    align-items: center;
    padding: 1.4rem 1.5rem;
}

.article-row + .article-row {
    border-top: 1px solid var(--border-hairline);
}

.article-row-meta {
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
    font-size: 0.82rem;
}

.article-author {
    color: var(--ink-muted);
}

.article-row-title {
    font-family: var(--font-serif);
    font-size: 1.25rem;
    margin: 0 0 0.3rem;
}

.article-row-title a {
    border-bottom: 1px solid transparent;
    transition: color var(--transition-gentle), border-color var(--transition-gentle);
}

.article-row-title a:hover {
    color: var(--accent-terracotta);
    border-bottom-color: var(--accent-terracotta);
}

.article-row-subtitle {
    margin: 0;
    font-size: 0.94rem;
    color: var(--ink-secondary);
}

/* Filter Bar */
.filter-bar {
    display: grid;
    grid-template-columns: 2fr 1fr 1fr auto;
    gap: 1rem;
    align-items: end;
    background-color: var(--bg-card);
    border: 1px solid var(--border-hairline);
    padding: 1.2rem;
    margin-bottom: 1.5rem;
}

.filter-bar-articles {
    grid-template-columns: 2fr 1fr auto;
}

.filter-group {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
}

.filter-label {
    font-size: 0.76rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--ink-muted);
}

.filter-bar input,
.filter-bar select,
.editorial-form input[type="text"],
.editorial-form input[type="search"],
.editorial-form select,
.editorial-form textarea {
    width: 100%;
    font-family: var(--font-sans);
    font-size: 0.95rem;
    color: var(--ink-primary);
    background-color: var(--bg-cream);
    border: 1px solid var(--border-strong);
    border-radius: 3px;
    padding: 0.6rem 0.75rem;
    transition: border-color var(--transition-gentle), background-color var(--transition-gentle);
}

.filter-bar input:focus,
.filter-bar select:focus,
.editorial-form input:focus,
.editorial-form select:focus,
.editorial-form textarea:focus {
    outline: none;
    border-color: var(--accent-terracotta);
    background-color: #ffffff;
}

.results-bar {
    margin-bottom: 1.25rem;
}

.results-count {
    margin: 0;
    font-size: 0.88rem;
    color: var(--ink-muted);
}

/* Detail Pages */
.detail-page {
    padding: 2.25rem 0 4rem;
}

.breadcrumb {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.84rem;
    color: var(--ink-muted);
    margin-bottom: 1.75rem;
}

.breadcrumb a {
    border-bottom: 1px solid transparent;
    transition: color var(--transition-gentle), border-color var(--transition-gentle);
}

.breadcrumb a:hover {
    color: var(--accent-terracotta);
    border-bottom-color: var(--accent-terracotta);
}

.detail-header,
.article-header {
    padding-bottom: 1.75rem;
    margin-bottom: 2rem;
    border-bottom: 1px solid var(--border-hairline);
}

.detail-meta-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    font-size: 0.86rem;
    color: var(--ink-muted);
    margin-bottom: 0.75rem;
}

.detail-title,
.article-title {
    font-size: clamp(1.9rem, 3.6vw, 2.7rem);
    margin-bottom: 0.85rem;
}

.detail-lead,
.article-subtitle {
    margin: 0;
    font-size: 1.12rem;
    color: var(--ink-secondary);
    max-width: 62ch;
}

.detail-layout {
    display: grid;
    grid-template-columns: 1.7fr 1fr;
    gap: 2.75rem;
    align-items: start;
}

.detail-figure {
    margin: 0 0 2rem;
    border: 1px solid var(--border-hairline);
    background-color: var(--bg-card);
    padding: 0.5rem;
}

.detail-figure img {
    width: 100%;
    max-height: 480px;
    object-fit: cover;
}

.detail-plate {
    margin-bottom: 2rem;
    padding: 2rem;
    background: var(--grad-plate);
    border: 1px solid var(--border-hairline);
    border-left: 4px solid var(--accent-terracotta);
}

.plate-eyebrow {
    margin: 0 0 0.4rem;
    font-size: 0.74rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.12em;
    color: var(--accent-terracotta);
}

.plate-heading {
    margin: 0 0 0.25rem;
    font-family: var(--font-serif);
    font-size: 1.35rem;
    font-weight: 700;
}

.plate-sub {
    margin: 0;
    font-size: 0.92rem;
    color: var(--ink-secondary);
}

.prose-body {
    font-family: var(--font-serif);
    font-size: 1.07rem;
    line-height: 1.8;
    color: var(--ink-primary);
    max-width: 68ch;
}

.prose-body p {
    margin: 0 0 1.25rem;
}

.article-prose p:first-child::first-letter {
    float: left;
    font-size: 3.1rem;
    line-height: 0.88;
    padding-right: 0.5rem;
    padding-top: 0.2rem;
    font-weight: 700;
    color: var(--accent-terracotta);
}

.facts-box {
    background: var(--grad-card-warm);
    border: 1px solid var(--border-hairline);
    border-top: 3px solid transparent;
    border-image: var(--grad-accent-bar) 1;
    padding: 1.5rem;
}

.upload-box {
    margin-top: 1.5rem;
    background: var(--grad-card-warm);
    border: 1px solid var(--border-hairline);
    padding: 1.5rem;
}

.upload-note {
    margin: 0 0 1rem;
    font-size: 0.86rem;
    color: var(--ink-secondary);
}

.upload-form .form-field {
    margin-bottom: 0.75rem;
}

.upload-form input[type="file"] {
    width: 100%;
    font-size: 0.88rem;
    color: var(--ink-secondary);
}

.article-upload-box {
    margin-top: 2.5rem;
}

.upload-inline-row {
    display: flex;
    align-items: center;
    gap: 1rem;
    flex-wrap: wrap;
}

.upload-inline-row input[type="file"] {
    flex: 1;
    min-width: 200px;
}

.facts-title {
    font-family: var(--font-serif);
    font-size: 1.15rem;
    margin: 0 0 1rem;
}

.facts-list {
    margin: 0;
}

.fact-item {
    padding: 0.7rem 0;
    border-top: 1px solid var(--border-hairline);
}

.fact-item dt {
    font-size: 0.74rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--ink-muted);
    margin-bottom: 0.2rem;
}

.fact-item dd {
    margin: 0;
    font-size: 0.94rem;
    color: var(--ink-primary);
}

.related-section {
    margin-top: 3rem;
    padding-top: 2rem;
    border-top: 1px solid var(--border-hairline);
}

.related-heading {
    font-family: var(--font-serif);
    font-size: 1.3rem;
    margin: 0 0 1rem;
}

.related-list {
    display: grid;
    gap: 1rem;
}

.related-card {
    display: block;
    background-color: var(--bg-card);
    border: 1px solid var(--border-hairline);
    padding: 1.15rem;
    transition: border-color var(--transition-gentle);
}

.related-card:hover {
    border-color: var(--accent-terracotta);
}

.related-card h3 {
    font-family: var(--font-serif);
    font-size: 1.1rem;
    margin: 0.35rem 0 0.25rem;
}

.related-card p {
    margin: 0;
    font-size: 0.9rem;
    color: var(--ink-secondary);
}

.article-footer {
    margin-top: 3rem;
    padding-top: 1.5rem;
    border-top: 1px solid var(--border-hairline);
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 1rem;
}

/* Forms */
.editorial-form {
    background-color: var(--bg-card);
    border: 1px solid var(--border-hairline);
    padding: 2rem;
}

.form-grid-2 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 1.2rem;
}

.form-field {
    margin-bottom: 1.25rem;
}

.form-field label {
    display: block;
    font-size: 0.86rem;
    font-weight: 600;
    margin-bottom: 0.4rem;
    color: var(--ink-primary);
}

.required {
    color: var(--accent-terracotta);
}

.field-hint {
    margin: 0.4rem 0 0;
    font-size: 0.82rem;
    color: var(--ink-muted);
}

.form-actions {
    display: flex;
    align-items: center;
    gap: 0.85rem;
    margin-top: 1.5rem;
    flex-wrap: wrap;
}

.form-status {
    padding: 0.9rem 1rem;
    border-radius: 3px;
    margin-bottom: 1.5rem;
    font-size: 0.94rem;
    animation: softFadeIn 220ms ease-out;
}

.form-status.is-error {
    background-color: var(--error-bg);
    color: var(--error-ink);
    border: 1px solid #ecc6c1;
}

.form-status.is-success {
    background-color: var(--success-bg);
    color: var(--success-ink);
    border: 1px solid #bdddc6;
}

.form-status a {
    font-weight: 600;
    text-decoration: underline;
    margin-left: 0.4rem;
}

/* Empty State */
.empty-state {
    background-color: var(--bg-card);
    border: 1px dashed var(--border-strong);
    padding: 2.5rem 1.5rem;
    text-align: center;
    color: var(--ink-secondary);
}

/* Footer */
.site-footer {
    border-top: 1px solid var(--border-hairline);
    background: var(--grad-tinted);
    padding: 2.25rem 0;
}

.footer-inner {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 2rem;
    flex-wrap: wrap;
}

.footer-brand {
    font-family: var(--font-serif);
    font-weight: 700;
    margin: 0 0 0.35rem;
}

.footer-note {
    margin: 0;
    font-size: 0.88rem;
    color: var(--ink-muted);
    max-width: 48ch;
}

.footer-links {
    display: flex;
    gap: 1.35rem;
    flex-wrap: wrap;
    font-size: 0.9rem;
    color: var(--ink-secondary);
}

.footer-links a {
    border-bottom: 1px solid transparent;
    transition: color var(--transition-gentle), border-color var(--transition-gentle);
}

.footer-links a:hover {
    color: var(--accent-terracotta);
    border-bottom-color: var(--accent-terracotta);
}

/* Responsive Adjustments */
@media (max-width: 920px) {
    .hero-grid,
    .detail-layout {
        grid-template-columns: 1fr;
    }

    .card-grid {
        grid-template-columns: repeat(2, 1fr);
    }

    .filter-bar,
    .filter-bar-articles {
        grid-template-columns: 1fr 1fr;
    }

    .article-row {
        grid-template-columns: 1fr;
        gap: 0.5rem;
    }
}

@media (max-width: 620px) {
    .card-grid,
    .journal-grid,
    .form-grid-2,
    .filter-bar,
    .filter-bar-articles {
        grid-template-columns: 1fr;
    }

    .editorial-form {
        padding: 1.35rem;
    }
}
```

---

## static/js/main.js

**Purpose:** Vanilla JavaScript client interactivity using only standard DOM APIs and `fetch()`.

**Key Security & Engineering Practices:**
- **XSS Prevention (`makeEl`)**: Never builds HTML strings with `innerHTML` for user-supplied data; uses `document.createElement` and `.textContent = ...` so `<script>` tags in names/descriptions render strictly as harmless text.
- **Debounced Search (`debounce`)**: Waits 220ms after typing stops before calling `/api/places` or `/api/articles`, reducing unnecessary server requests.
- **History Sync (`window.history.replaceState`)**: Keeps the browser address bar synchronized with active search/filters.
- **Reusable Photo Uploader (`setupPhotoUpload`)**: Shared helper handling `FormData` upload and live DOM image replacement on both `place_detail.html` and `article_detail.html`.

### Source Code (`static/js/main.js`)

```javascript
// Karnataka Heritage Archive — Vanilla JavaScript (DOM + fetch)

document.addEventListener("DOMContentLoaded", () => {
    setupPlacesFilters();
    setupArticlesFilters();
    setupPlaceForm();
    setupArticleForm();
    setupPhotoUpload({
        formId: "place-photo-form",
        inputId: "update-place-image",
        buttonId: "place-photo-btn",
        statusId: "place-photo-status",
        mediaContainerId: "place-media-container",
        headingId: "place-photo-heading",
        updatedHeadingText: "Update Place Photo",
        itemKey: "place",
    });
    setupPhotoUpload({
        formId: "article-photo-form",
        inputId: "update-article-image",
        buttonId: "article-photo-btn",
        statusId: "article-photo-status",
        mediaContainerId: "article-media-container",
        headingId: "article-photo-heading",
        updatedHeadingText: "Update Cover Image",
        itemKey: "article",
    });
});

// Small helper to delay search requests until typing pauses
function debounce(fn, delayMs) {
    let timerId = null;
    return (...args) => {
        clearTimeout(timerId);
        timerId = setTimeout(() => fn(...args), delayMs);
    };
}

// Safely create an element with optional className and textContent (prevents XSS)
function makeEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) {
        el.className = className;
    }
    if (text !== undefined && text !== null) {
        el.textContent = String(text);
    }
    return el;
}

// Show a status banner above a form, optionally with a safe link to the created entry
function showFormStatus(box, isError, message, linkHref, linkLabel) {
    box.textContent = "";
    box.classList.remove("is-hidden", "is-error", "is-success");
    box.classList.add(isError ? "is-error" : "is-success");

    const textSpan = makeEl("span", "", message);
    box.appendChild(textSpan);

    if (linkHref && linkLabel) {
        const link = makeEl("a", "", linkLabel);
        link.href = linkHref;
        box.appendChild(link);
    }
}

// ---------------------------------------------------------------------------
// 1. Live Search & Filtering for Places (/places -> GET /api/places)
// ---------------------------------------------------------------------------

function buildPlaceCard(place) {
    const article = makeEl("article", "heritage-card");
    const link = makeEl("a", "card-link-wrap");
    link.href = `/places/${encodeURIComponent(place.id)}`;

    if (place.image_url) {
        const media = makeEl("div", "card-media");
        const img = document.createElement("img");
        img.src = place.image_url;
        img.alt = place.name;
        img.loading = "lazy";
        media.appendChild(img);
        link.appendChild(media);
    } else {
        const plate = makeEl("div", "card-plate");
        plate.appendChild(makeEl("span", "plate-region", place.region));
        plate.appendChild(makeEl("span", "plate-district", `${place.district} District`));
        link.appendChild(plate);
    }

    const body = makeEl("div", "card-body");
    const meta = makeEl("div", "card-meta");
    meta.appendChild(makeEl("span", "meta-tag", place.category));
    meta.appendChild(makeEl("span", "meta-sep", "·"));
    meta.appendChild(makeEl("span", "meta-district", place.district));

    body.appendChild(meta);
    body.appendChild(makeEl("h2", "card-title", place.name));
    body.appendChild(makeEl("p", "card-era", place.era));
    body.appendChild(makeEl("p", "card-summary", place.short_summary));

    link.appendChild(body);
    article.appendChild(link);
    return article;
}

function setupPlacesFilters() {
    const form = document.getElementById("places-filter-form");
    const grid = document.getElementById("places-grid");
    if (!form || !grid) return;

    const searchInput = document.getElementById("place-search");
    const categorySelect = document.getElementById("place-category");
    const regionSelect = document.getElementById("place-region");
    const resetBtn = document.getElementById("places-reset-btn");
    const countLabel = document.getElementById("places-count");
    const emptyBox = document.getElementById("places-empty");

    async function fetchFilteredPlaces() {
        const params = new URLSearchParams();
        const q = searchInput.value.trim();
        const category = categorySelect.value;
        const region = regionSelect.value;

        if (q) params.set("q", q);
        if (category) params.set("category", category);
        if (region) params.set("region", region);

        const queryString = params.toString();
        const apiUrl = queryString ? `/api/places?${queryString}` : "/api/places";

        // Keep browser URL in sync so filtered views can be bookmarked
        const pageUrl = queryString ? `/places?${queryString}` : "/places";
        window.history.replaceState(null, "", pageUrl);

        try {
            const response = await fetch(apiUrl);
            if (!response.ok) return;
            const data = await response.json();

            grid.textContent = "";
            for (const place of data.places) {
                grid.appendChild(buildPlaceCard(place));
            }

            const noun = data.count === 1 ? "place" : "places";
            countLabel.textContent = `Showing ${data.count} heritage ${noun}`;
            emptyBox.classList.toggle("is-hidden", data.count > 0);
        } catch (err) {
            console.error("Could not load places:", err);
        }
    }

    const debouncedFetch = debounce(fetchFilteredPlaces, 220);
    searchInput.addEventListener("input", debouncedFetch);
    categorySelect.addEventListener("change", fetchFilteredPlaces);
    regionSelect.addEventListener("change", fetchFilteredPlaces);

    form.addEventListener("submit", (event) => {
        event.preventDefault();
        fetchFilteredPlaces();
    });

    resetBtn.addEventListener("click", () => {
        searchInput.value = "";
        categorySelect.value = "";
        regionSelect.value = "";
        fetchFilteredPlaces();
    });
}

// ---------------------------------------------------------------------------
// 2. Live Search & Filtering for Articles (/articles -> GET /api/articles)
// ---------------------------------------------------------------------------

function buildArticleCard(article) {
    const card = makeEl("article", "journal-card");
    const link = makeEl("a", "card-link-wrap");
    link.href = `/articles/${encodeURIComponent(article.id)}`;

    if (article.image_url) {
        const media = makeEl("div", "card-media");
        const img = document.createElement("img");
        img.src = article.image_url;
        img.alt = article.title;
        img.loading = "lazy";
        media.appendChild(img);
        link.appendChild(media);
    }

    const body = makeEl("div", "card-body");
    const meta = makeEl("div", "card-meta");
    meta.appendChild(makeEl("span", "meta-tag", article.topic));
    meta.appendChild(makeEl("span", "meta-sep", "·"));
    meta.appendChild(makeEl("span", "", article.author));

    body.appendChild(meta);
    body.appendChild(makeEl("h2", "card-title", article.title));

    if (article.subtitle) {
        body.appendChild(makeEl("p", "card-summary", article.subtitle));
    }
    if (article.related_place) {
        body.appendChild(makeEl("p", "card-related", `Site focus: ${article.related_place}`));
    }

    link.appendChild(body);
    card.appendChild(link);
    return card;
}

function setupArticlesFilters() {
    const form = document.getElementById("articles-filter-form");
    const grid = document.getElementById("articles-grid");
    if (!form || !grid) return;

    const searchInput = document.getElementById("article-search");
    const topicSelect = document.getElementById("article-topic");
    const resetBtn = document.getElementById("articles-reset-btn");
    const countLabel = document.getElementById("articles-count");
    const emptyBox = document.getElementById("articles-empty");

    async function fetchFilteredArticles() {
        const params = new URLSearchParams();
        const q = searchInput.value.trim();
        const topic = topicSelect.value;

        if (q) params.set("q", q);
        if (topic) params.set("topic", topic);

        const queryString = params.toString();
        const apiUrl = queryString ? `/api/articles?${queryString}` : "/api/articles";
        const pageUrl = queryString ? `/articles?${queryString}` : "/articles";
        window.history.replaceState(null, "", pageUrl);

        try {
            const response = await fetch(apiUrl);
            if (!response.ok) return;
            const data = await response.json();

            grid.textContent = "";
            for (const item of data.articles) {
                grid.appendChild(buildArticleCard(item));
            }

            const noun = data.count === 1 ? "article" : "articles";
            countLabel.textContent = `Showing ${data.count} ${noun}`;
            emptyBox.classList.toggle("is-hidden", data.count > 0);
        } catch (err) {
            console.error("Could not load articles:", err);
        }
    }

    const debouncedFetch = debounce(fetchFilteredArticles, 220);
    searchInput.addEventListener("input", debouncedFetch);
    topicSelect.addEventListener("change", fetchFilteredArticles);

    form.addEventListener("submit", (event) => {
        event.preventDefault();
        fetchFilteredArticles();
    });

    resetBtn.addEventListener("click", () => {
        searchInput.value = "";
        topicSelect.value = "";
        fetchFilteredArticles();
    });
}

// ---------------------------------------------------------------------------
// 3. Submit Add Place Form (/places/add -> POST /api/places)
// ---------------------------------------------------------------------------

function setupPlaceForm() {
    const form = document.getElementById("add-place-form");
    if (!form) return;

    const statusBox = document.getElementById("place-form-status");
    const submitBtn = document.getElementById("place-submit-btn");

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        submitBtn.disabled = true;
        submitBtn.textContent = "Saving...";

        const formData = new FormData(form);

        try {
            const response = await fetch("/api/places", {
                method: "POST",
                body: formData,
            });
            const data = await response.json();

            if (!response.ok) {
                showFormStatus(statusBox, true, data.error || "Could not save place.");
                return;
            }

            form.reset();
            showFormStatus(
                statusBox,
                false,
                "Heritage place saved to the archive.",
                `/places/${encodeURIComponent(data.place.id)}`,
                "View place page"
            );
        } catch (err) {
            showFormStatus(statusBox, true, "Network error while saving. Please try again.");
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = "Save Heritage Place";
        }
    });
}

// ---------------------------------------------------------------------------
// 4. Submit Write Article Form (/articles/write -> POST /api/articles)
// ---------------------------------------------------------------------------

function setupArticleForm() {
    const form = document.getElementById("write-article-form");
    if (!form) return;

    const statusBox = document.getElementById("article-form-status");
    const submitBtn = document.getElementById("article-submit-btn");

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        submitBtn.disabled = true;
        submitBtn.textContent = "Publishing...";

        const formData = new FormData(form);

        try {
            const response = await fetch("/api/articles", {
                method: "POST",
                body: formData,
            });
            const data = await response.json();

            if (!response.ok) {
                showFormStatus(statusBox, true, data.error || "Could not publish article.");
                return;
            }

            form.reset();
            showFormStatus(
                statusBox,
                false,
                "Article published to the journal.",
                `/articles/${encodeURIComponent(data.article.id)}`,
                "Read published article"
            );
        } catch (err) {
            showFormStatus(statusBox, true, "Network error while publishing. Please try again.");
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = "Publish Article";
        }
    });
}

// ---------------------------------------------------------------------------
// 5. Add or Update Image for Existing Places & Articles
// ---------------------------------------------------------------------------

function setupPhotoUpload(config) {
    const form = document.getElementById(config.formId);
    if (!form) return;

    const fileInput = document.getElementById(config.inputId);
    const submitBtn = document.getElementById(config.buttonId);
    const statusBox = document.getElementById(config.statusId);
    const mediaContainer = document.getElementById(config.mediaContainerId);
    const heading = document.getElementById(config.headingId);
    const defaultLabel = submitBtn.textContent;

    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        if (!fileInput.files || fileInput.files.length === 0) {
            showFormStatus(statusBox, true, "Please choose a JPG, PNG, or WEBP image first.");
            return;
        }

        submitBtn.disabled = true;
        submitBtn.textContent = "Uploading...";

        const formData = new FormData(form);

        try {
            const response = await fetch(form.dataset.endpoint, {
                method: "POST",
                body: formData,
            });
            const data = await response.json();

            if (!response.ok) {
                showFormStatus(statusBox, true, data.error || "Could not upload image.");
                return;
            }

            const record = data[config.itemKey];
            if (record && record.image_url && mediaContainer) {
                const figure = makeEl("figure", "detail-figure fade-in");
                const img = document.createElement("img");
                img.src = record.image_url;
                img.alt = form.dataset.alt || "Uploaded heritage photograph";
                figure.appendChild(img);

                mediaContainer.textContent = "";
                mediaContainer.appendChild(figure);
            }

            if (heading && config.updatedHeadingText) {
                heading.textContent = config.updatedHeadingText;
            }

            form.reset();
            showFormStatus(statusBox, false, data.message || "Image saved.");
        } catch (err) {
            showFormStatus(statusBox, true, "Network error while uploading image.");
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = defaultLabel;
        }
    });
}
```
