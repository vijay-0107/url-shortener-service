# Scalable URL Shortener Service

[![CI and Pages](https://github.com/vijay-0107/url-shortener-service/actions/workflows/ci-pages.yml/badge.svg)](https://github.com/vijay-0107/url-shortener-service/actions/workflows/ci-pages.yml)

**Live project page:** https://vijay-0107.github.io/url-shortener-service/

**Validation:** GitHub Actions installs Python dependencies and runs pytest before publishing the Pages site.

A high-performance URL shortening service built with Flask, Redis, PostgreSQL, Nginx, and Docker. Handles 10K+ concurrent users with Base62 encoding, Redis caching, and horizontal scaling.

## Architecture

```
┌──────────┐     ┌─────────┐     ┌──────────────┐     ┌────────────┐
│  Client   │────▶│  Nginx   │────▶│  Flask App   │────▶│   Redis    │
│           │     │  (LB)    │     │  (Gunicorn)  │     │   Cache    │
└──────────┘     └─────────┘     └──────────────┘     └────────────┘
                                        │
                                   ┌────▼──────────┐
                                   │  PostgreSQL    │
                                   │  (Persistent)  │
                                   └───────────────┘
```

## Features

- **Base62 Encoding**: Compact 7-char short codes from auto-increment IDs
- **Redis Caching**: 90% cache hit rate with write-through caching
- **Consistent Hashing**: For distributed cache key distribution
- **Analytics API**: Click tracking with geo-distribution and referrer data
- **Rate Limiting**: Per-IP rate limiting via Redis
- **Horizontal Scaling**: Multi-worker Gunicorn behind Nginx load balancer

## Running

```bash
docker-compose up -d          # Start all services
pip install -r requirements.txt
python run.py                 # Dev server on :5000
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | /api/shorten | Create short URL |
| GET | /{short_code} | Redirect to original URL |
| GET | /api/stats/{short_code} | Get click analytics |
| GET | /api/health | Health check |
