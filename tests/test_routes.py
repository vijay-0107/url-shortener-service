import pytest
import json
from unittest.mock import MagicMock, patch
from app import create_app


@pytest.fixture
def app():
    """Create test app with mocked database and cache."""
    with patch("app.Database") as MockDB, patch("app.RedisCache") as MockCache:
        mock_db = MagicMock()
        mock_cache = MagicMock()
        mock_cache.check_rate_limit.return_value = (True, 59)
        mock_cache.get_url.return_value = None
        MockDB.return_value = mock_db
        MockCache.return_value = mock_cache

        application = create_app()
        application.db = mock_db
        application.cache = mock_cache
        application.config["TESTING"] = True
        yield application


@pytest.fixture
def client(app):
    return app.test_client()


class TestShortenEndpoint:
    def test_shorten_success(self, client, app):
        app.db.get_url_by_original.return_value = None
        app.db.insert_url.return_value = 1

        response = client.post(
            "/api/shorten",
            data=json.dumps({"url": "https://example.com"}),
            content_type="application/json",
        )
        assert response.status_code == 201
        data = response.get_json()
        assert "short_url" in data
        assert "short_code" in data
        assert data["original_url"] == "https://example.com"

    def test_shorten_existing_url(self, client, app):
        app.db.get_url_by_original.return_value = {"short_code": "abc123"}

        response = client.post(
            "/api/shorten",
            data=json.dumps({"url": "https://example.com"}),
            content_type="application/json",
        )
        assert response.status_code == 200
        data = response.get_json()
        assert data["existing"] is True
        assert data["short_code"] == "abc123"

    def test_shorten_missing_url(self, client):
        response = client.post(
            "/api/shorten",
            data=json.dumps({}),
            content_type="application/json",
        )
        assert response.status_code == 400

    def test_shorten_invalid_url(self, client):
        response = client.post(
            "/api/shorten",
            data=json.dumps({"url": "not-a-url"}),
            content_type="application/json",
        )
        assert response.status_code == 400

    def test_rate_limit_exceeded(self, client, app):
        app.cache.check_rate_limit.return_value = (False, 0)

        response = client.post(
            "/api/shorten",
            data=json.dumps({"url": "https://example.com"}),
            content_type="application/json",
        )
        assert response.status_code == 429


class TestRedirectEndpoint:
    def test_redirect_from_cache(self, client, app):
        app.cache.get_url.return_value = "https://example.com"

        response = client.get("/abc123")
        assert response.status_code == 302
        assert response.headers["Location"] == "https://example.com"

    def test_redirect_from_db(self, client, app):
        app.cache.get_url.return_value = None
        app.db.get_url_by_code.return_value = {
            "original_url": "https://example.com",
        }

        response = client.get("/abc123")
        assert response.status_code == 302
        app.cache.set_url.assert_called_with("abc123", "https://example.com")

    def test_redirect_not_found(self, client, app):
        app.cache.get_url.return_value = None
        app.db.get_url_by_code.return_value = None

        response = client.get("/missing")
        assert response.status_code == 404


class TestStatsEndpoint:
    def test_stats_success(self, client, app):
        app.db.get_url_by_code.return_value = {
            "original_url": "https://example.com",
            "created_at": None,
        }
        app.db.get_click_stats.return_value = {
            "total_clicks": 42,
            "unique_visitors": 30,
            "first_click": None,
            "last_click": None,
            "top_referrers": [],
        }

        response = client.get("/api/stats/abc123")
        assert response.status_code == 200
        data = response.get_json()
        assert data["total_clicks"] == 42

    def test_stats_not_found(self, client, app):
        app.db.get_url_by_code.return_value = None

        response = client.get("/api/stats/nonexistent")
        assert response.status_code == 404


class TestHealthEndpoint:
    def test_health_check(self, client, app):
        app.cache.get_cache_stats.return_value = {"available": True}

        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.get_json()
        assert data["status"] == "healthy"
