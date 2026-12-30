import sqlite3
import pymysql
import logging
import ssl
from threading import Lock
from app.config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("DatabaseManager")

class DatabaseUnavailable(Exception):
    """Database-backed features are temporarily unavailable."""


class DatabaseManager:
    def __init__(self, app=None):
        self.use_sqlite = Config.USE_SQLITE
        self.sqlite_path = Config.SQLITE_DB_PATH
        self.mysql_config = {
            'host': Config.MYSQL_HOST,
            'port': Config.MYSQL_PORT,
            'user': Config.MYSQL_USER,
            'password': Config.MYSQL_PASSWORD,
            'database': Config.MYSQL_DATABASE,
            'cursorclass': pymysql.cursors.DictCursor,
            'connect_timeout': 5,
            'read_timeout': 5,
            'write_timeout': 5,
            'charset': 'utf8mb4'
        }
        self.active_engine = "SQLITE" if self.use_sqlite else "MYSQL"
        self._initialized = False
        self._init_lock = Lock()
        if Config.MYSQL_SSL:
            self.mysql_config['ssl'] = ssl.create_default_context()

    def _ensure_initialized(self):
        if self._initialized:
            return
        with self._init_lock:
            if self._initialized:
                return
            if Config.IS_VERCEL and self.use_sqlite:
                raise DatabaseUnavailable("SQLite cannot persist accounts on Vercel.")
            if not self.use_sqlite and not (Config.MYSQL_HOST and Config.MYSQL_USER and Config.MYSQL_DATABASE):
                raise DatabaseUnavailable("Hosted database is not configured.")
            try:
                self._init_db()
            except (pymysql.err.MySQLError, sqlite3.Error, OSError) as exc:
                logger.warning("Database initialization failed (%s)", type(exc).__name__)
                raise DatabaseUnavailable("Database initialization failed.") from exc
            self._initialized = True

    def _get_mysql_connection(self):
        return pymysql.connect(**self.mysql_config)

    def _get_sqlite_connection(self):
        conn = sqlite3.connect(self.sqlite_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self):
        if not self.use_sqlite:
            conn = self._get_mysql_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        username VARCHAR(80) NOT NULL UNIQUE,
                        email VARCHAR(120) NOT NULL UNIQUE,
                        password_hash VARCHAR(255) NOT NULL,
                        default_city VARCHAR(100) DEFAULT 'London',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)
                    cursor.execute("""
                    CREATE TABLE IF NOT EXISTS favorite_locations (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        user_id INT NOT NULL,
                        city_name VARCHAR(100) NOT NULL,
                        country VARCHAR(100) DEFAULT '',
                        latitude DECIMAL(10, 6) NOT NULL,
                        longitude DECIMAL(10, 6) NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                        UNIQUE KEY user_city_unique (user_id, city_name)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)
                    cursor.execute("""
                    CREATE TABLE IF NOT EXISTS weather_history (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        city_name VARCHAR(100) NOT NULL,
                        latitude DECIMAL(10, 6) NOT NULL,
                        longitude DECIMAL(10, 6) NOT NULL,
                        temp_c FLOAT NOT NULL,
                        condition_text VARCHAR(100) NOT NULL,
                        humidity INT NOT NULL,
                        wind_kph FLOAT NOT NULL,
                        uv_index FLOAT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)
                    cursor.execute("""
                    CREATE TABLE IF NOT EXISTS aqi_history (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        city_name VARCHAR(100) NOT NULL,
                        latitude DECIMAL(10, 6) NOT NULL,
                        longitude DECIMAL(10, 6) NOT NULL,
                        aqi_value INT NOT NULL,
                        aqi_category VARCHAR(50) NOT NULL,
                        pm25 FLOAT DEFAULT 0,
                        pm10 FLOAT DEFAULT 0,
                        co FLOAT DEFAULT 0,
                        no2 FLOAT DEFAULT 0,
                        so2 FLOAT DEFAULT 0,
                        o3 FLOAT DEFAULT 0,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)
                conn.commit()
                logger.info("MySQL database initialized")
            finally:
                conn.close()
            return

        # Local SQLite initialization only.
        self.active_engine = "SQLITE"
        conn = self._get_sqlite_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                default_city TEXT DEFAULT 'London',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            """)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS favorite_locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                city_name TEXT NOT NULL,
                country TEXT DEFAULT '',
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                UNIQUE(user_id, city_name)
            );
            """)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS weather_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city_name TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                temp_c REAL NOT NULL,
                condition_text TEXT NOT NULL,
                humidity INTEGER NOT NULL,
                wind_kph REAL NOT NULL,
                uv_index REAL NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            """)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS aqi_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city_name TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                aqi_value INTEGER NOT NULL,
                aqi_category TEXT NOT NULL,
                pm25 REAL DEFAULT 0,
                pm10 REAL DEFAULT 0,
                co REAL DEFAULT 0,
                no2 REAL DEFAULT 0,
                so2 REAL DEFAULT 0,
                o3 REAL DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            """)
            conn.commit()
        finally:
            conn.close()
        logger.info(f"Initialized SQLite database at {self.sqlite_path}")

    def execute_query(self, query_sql, params=(), fetch_one=False, fetch_all=False, commit=False):
        """Run parameterized SQL against the configured database."""
        self._ensure_initialized()
        try:
            if self.active_engine == "MYSQL":
                conn = self._get_mysql_connection()
                query_sql = query_sql.replace('?', '%s')
            else:
                conn = self._get_sqlite_connection()
        except (pymysql.err.MySQLError, sqlite3.Error, OSError) as exc:
            raise DatabaseUnavailable("Database connection failed.") from exc

        try:
            cursor = conn.cursor()
            cursor.execute(query_sql, params)
            if commit:
                conn.commit()
                return cursor.lastrowid
            if fetch_one:
                row = cursor.fetchone()
                return dict(row) if row is not None else None
            if fetch_all:
                return [dict(row) for row in cursor.fetchall()]
            return None
        except (pymysql.OperationalError, pymysql.InterfaceError, sqlite3.OperationalError) as exc:
            raise DatabaseUnavailable("Database query failed.") from exc
        finally:
            conn.close()

db_manager = DatabaseManager()
