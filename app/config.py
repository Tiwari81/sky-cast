import os
import secrets
from dotenv import load_dotenv

load_dotenv()


def env_flag(name, default=False):
    return os.getenv(name, str(default)).lower() in ('true', '1', 't', 'yes')


class Config:
    IS_VERCEL = env_flag('VERCEL') or bool(os.getenv('VERCEL_ENV'))
    # A local-only random key is safe for development; hosted instances must share a key.
    SECRET_KEY = os.getenv('SECRET_KEY') or (None if IS_VERCEL else secrets.token_hex(32))

    # Hosted MySQL must use an existing database and a dedicated user.
    MYSQL_HOST = os.getenv('MYSQL_HOST', '').strip()
    MYSQL_PORT = int(os.getenv('MYSQL_PORT') or 3306)
    MYSQL_USER = os.getenv('MYSQL_USER', '')
    MYSQL_PASSWORD = os.getenv('MYSQL_PASSWORD', '')
    MYSQL_DATABASE = os.getenv('MYSQL_DATABASE', 'skycast_db')
    MYSQL_SSL = env_flag('MYSQL_SSL', IS_VERCEL)

    # SQLite is suitable for local development, not a serverless user database.
    USE_SQLITE = env_flag('USE_SQLITE', not IS_VERCEL and not MYSQL_HOST)
    SQLITE_DB_PATH = os.getenv('SQLITE_DB_PATH', 'skycast.db')

    # External API defaults (Open-Meteo)
    OPEN_METEO_WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
    OPEN_METEO_AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
    OPEN_METEO_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
    OPEN_METEO_REVERSE_GEO_URL = "https://nominatim.openstreetmap.org/reverse"
    OPEN_METEO_HISTORICAL_URL = "https://archive-api.open-meteo.com/v1/archive"
