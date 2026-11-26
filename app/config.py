import os
class Config:
    DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    DATABASE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "instance", "ibra_ai.db")
