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
