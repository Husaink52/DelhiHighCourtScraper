from flask import Flask
from dotenv import load_dotenv
import os

load_dotenv()

def create_app(config_name=None):
    app = Flask(__name__)

    # Determine config mode
    config_name = config_name or os.getenv('FLASK_ENV', 'development')

    # Load appropriate configuration
    if config_name == 'production':
        from config import ProductionConfig
        app.config.from_object(ProductionConfig)
    else:
        from config import DevelopmentConfig
        app.config.from_object(DevelopmentConfig)

    # Initialize database within app context
    from . import db
    with app.app_context():
        db.init_db()

    # Register blueprint routes
    from . import routes
    app.register_blueprint(routes.bp)

    return app
