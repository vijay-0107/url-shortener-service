from flask import Flask
from app.config import Config
from app.database import Database
from app.cache import RedisCache


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Initialize services
    app.db = Database(Config)
    app.cache = RedisCache(Config)

    # Register routes
    from app.routes import api_bp, redirect_bp
    app.register_blueprint(api_bp)
    app.register_blueprint(redirect_bp)

    return app
