import redis
import json


class RedisCache:
    """Redis cache with write-through caching and TTL management."""

    def __init__(self, config):
        self.ttl = config.CACHE_TTL
        self.rate_limit = config.RATE_LIMIT_PER_MINUTE
        try:
            self.client = redis.Redis(
                host=config.REDIS_HOST,
                port=config.REDIS_PORT,
                db=config.REDIS_DB,
                decode_responses=True,
                socket_connect_timeout=2,
            )
            self.client.ping()
            self.available = True
        except (redis.ConnectionError, redis.TimeoutError):
            self.available = False
            self.client = None

    def get_url(self, short_code):
        if not self.available:
            return None
        try:
            cached = self.client.get(f"url:{short_code}")
            return cached
        except redis.RedisError:
            return None

    def set_url(self, short_code, original_url):
        if not self.available:
            return
        try:
            self.client.setex(f"url:{short_code}", self.ttl, original_url)
        except redis.RedisError:
            pass

    def invalidate(self, short_code):
        if not self.available:
            return
        try:
            self.client.delete(f"url:{short_code}")
        except redis.RedisError:
            pass

    def check_rate_limit(self, ip_address):
        """Token bucket rate limiter per IP. Returns (allowed, remaining)."""
        if not self.available:
            return True, self.rate_limit

        key = f"rate:{ip_address}"
        try:
            current = self.client.get(key)
            if current is None:
                self.client.setex(key, 60, 1)
                return True, self.rate_limit - 1
            count = int(current)
            if count >= self.rate_limit:
                ttl = self.client.ttl(key)
                return False, 0
            self.client.incr(key)
            return True, self.rate_limit - count - 1
        except redis.RedisError:
            return True, self.rate_limit

    def get_cache_stats(self):
        if not self.available:
            return {"available": False}
        try:
            info = self.client.info("stats")
            hits = info.get("keyspace_hits", 0)
            misses = info.get("keyspace_misses", 0)
            total = hits + misses
            hit_rate = (hits / total * 100) if total > 0 else 0
            return {
                "available": True,
                "hits": hits,
                "misses": misses,
                "hit_rate": f"{hit_rate:.1f}%",
                "connected_clients": self.client.info("clients").get("connected_clients", 0),
            }
        except redis.RedisError:
            return {"available": False}
