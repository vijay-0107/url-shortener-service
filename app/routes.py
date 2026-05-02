from flask import Blueprint, request, jsonify, redirect, current_app
from app.utils import generate_short_code, is_valid_url
from datetime import datetime, timezone

api_bp = Blueprint("api", __name__, url_prefix="/api")
redirect_bp = Blueprint("redirect", __name__)


@api_bp.route("/shorten", methods=["POST"])
def shorten_url():
    """Create a shortened URL."""
    # Rate limiting
    allowed, remaining = current_app.cache.check_rate_limit(request.remote_addr)
    if not allowed:
        return jsonify({"error": "Rate limit exceeded. Try again later."}), 429

    data = request.get_json()
    if not data or "url" not in data:
        return jsonify({"error": "Missing 'url' field in request body"}), 400

    original_url = data["url"].strip()
    if not is_valid_url(original_url):
        return jsonify({"error": "Invalid URL. Must start with http:// or https://"}), 400

    # Check if URL already shortened
    existing = current_app.db.get_url_by_original(original_url)
    if existing:
        short_code = existing["short_code"]
        return jsonify({
            "short_url": f"{current_app.config['BASE_URL']}/{short_code}",
            "short_code": short_code,
            "original_url": original_url,
            "existing": True,
        }), 200

    # Generate new short code
    url_id = current_app.db.insert_url("placeholder", original_url)
    short_code = generate_short_code(url_id)

    # Update with real short code
    with current_app.db.cursor() as cur:
        cur.execute(
            "UPDATE urls SET short_code = %s WHERE id = %s", (short_code, url_id)
        )

    # Write-through cache
    current_app.cache.set_url(short_code, original_url)

    return jsonify({
        "short_url": f"{current_app.config['BASE_URL']}/{short_code}",
        "short_code": short_code,
        "original_url": original_url,
    }), 201


@redirect_bp.route("/<short_code>")
def redirect_to_url(short_code):
    """Redirect short code to original URL."""
    if not short_code or len(short_code) > 10:
        return jsonify({"error": "Invalid short code"}), 400

    # Try cache first
    original_url = current_app.cache.get_url(short_code)

    if not original_url:
        # Cache miss — query database
        url_data = current_app.db.get_url_by_code(short_code)
        if not url_data:
            return jsonify({"error": "Short URL not found"}), 404
        original_url = url_data["original_url"]
        # Populate cache
        current_app.cache.set_url(short_code, original_url)

    # Record analytics asynchronously (fire-and-forget)
    try:
        current_app.db.increment_click(short_code)
        current_app.db.record_click_event(
            short_code=short_code,
            ip_address=request.remote_addr,
            user_agent=request.headers.get("User-Agent", ""),
            referrer=request.headers.get("Referer", None),
        )
    except Exception:
        pass  # Don't block redirect on analytics failure

    return redirect(original_url, code=302)


@api_bp.route("/stats/<short_code>", methods=["GET"])
def get_stats(short_code):
    """Get click analytics for a short URL."""
    url_data = current_app.db.get_url_by_code(short_code)
    if not url_data:
        return jsonify({"error": "Short URL not found"}), 404

    click_stats = current_app.db.get_click_stats(short_code)

    return jsonify({
        "short_code": short_code,
        "original_url": url_data["original_url"],
        "created_at": url_data["created_at"].isoformat() if url_data["created_at"] else None,
        "total_clicks": click_stats.get("total_clicks", 0),
        "unique_visitors": click_stats.get("unique_visitors", 0),
        "first_click": click_stats["first_click"].isoformat() if click_stats.get("first_click") else None,
        "last_click": click_stats["last_click"].isoformat() if click_stats.get("last_click") else None,
        "top_referrers": click_stats.get("top_referrers", []),
    }), 200


@api_bp.route("/health", methods=["GET"])
def health():
    """Health check endpoint."""
    cache_stats = current_app.cache.get_cache_stats()
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cache": cache_stats,
    }), 200
