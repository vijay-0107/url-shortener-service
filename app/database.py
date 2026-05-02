import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager


class Database:
    """PostgreSQL database manager with connection pooling."""

    def __init__(self, config):
        self.config = config
        self._conn = None
        self._init_db()

    def _get_connection(self):
        if self._conn is None or self._conn.closed:
            self._conn = psycopg2.connect(
                host=self.config.POSTGRES_HOST,
                port=self.config.POSTGRES_PORT,
                database=self.config.POSTGRES_DB,
                user=self.config.POSTGRES_USER,
                password=self.config.POSTGRES_PASSWORD,
            )
            self._conn.autocommit = True
        return self._conn

    @contextmanager
    def cursor(self):
        conn = self._get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        try:
            yield cur
        finally:
            cur.close()

    def _init_db(self):
        try:
            conn = self._get_connection()
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS urls (
                    id BIGSERIAL PRIMARY KEY,
                    short_code VARCHAR(10) UNIQUE NOT NULL,
                    original_url TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW(),
                    expires_at TIMESTAMP,
                    click_count BIGINT DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_short_code ON urls(short_code);
                CREATE INDEX IF NOT EXISTS idx_original_url ON urls USING hash(original_url);

                CREATE TABLE IF NOT EXISTS click_events (
                    id BIGSERIAL PRIMARY KEY,
                    short_code VARCHAR(10) NOT NULL,
                    clicked_at TIMESTAMP DEFAULT NOW(),
                    ip_address INET,
                    user_agent TEXT,
                    referrer TEXT,
                    country VARCHAR(2)
                );
                CREATE INDEX IF NOT EXISTS idx_click_short_code ON click_events(short_code);
                CREATE INDEX IF NOT EXISTS idx_click_time ON click_events(clicked_at);
            """)
            cur.close()
        except psycopg2.OperationalError:
            # Database not available (e.g. during testing)
            pass

    def insert_url(self, short_code, original_url):
        with self.cursor() as cur:
            cur.execute(
                "INSERT INTO urls (short_code, original_url) VALUES (%s, %s) RETURNING id",
                (short_code, original_url),
            )
            return cur.fetchone()["id"]

    def get_url_by_code(self, short_code):
        with self.cursor() as cur:
            cur.execute(
                "SELECT id, short_code, original_url, created_at, click_count FROM urls WHERE short_code = %s",
                (short_code,),
            )
            return cur.fetchone()

    def get_url_by_original(self, original_url):
        with self.cursor() as cur:
            cur.execute(
                "SELECT short_code FROM urls WHERE original_url = %s",
                (original_url,),
            )
            return cur.fetchone()

    def increment_click(self, short_code):
        with self.cursor() as cur:
            cur.execute(
                "UPDATE urls SET click_count = click_count + 1 WHERE short_code = %s",
                (short_code,),
            )

    def record_click_event(self, short_code, ip_address, user_agent, referrer):
        with self.cursor() as cur:
            cur.execute(
                """INSERT INTO click_events (short_code, ip_address, user_agent, referrer)
                   VALUES (%s, %s, %s, %s)""",
                (short_code, ip_address, user_agent, referrer),
            )

    def get_click_stats(self, short_code):
        with self.cursor() as cur:
            cur.execute(
                """SELECT COUNT(*) as total_clicks,
                          COUNT(DISTINCT ip_address) as unique_visitors,
                          MIN(clicked_at) as first_click,
                          MAX(clicked_at) as last_click
                   FROM click_events WHERE short_code = %s""",
                (short_code,),
            )
            stats = cur.fetchone()

            cur.execute(
                """SELECT referrer, COUNT(*) as count
                   FROM click_events
                   WHERE short_code = %s AND referrer IS NOT NULL
                   GROUP BY referrer ORDER BY count DESC LIMIT 10""",
                (short_code,),
            )
            referrers = cur.fetchall()

            return {**stats, "top_referrers": referrers}
