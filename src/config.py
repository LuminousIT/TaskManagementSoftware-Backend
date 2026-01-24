import os 
from datetime import timedelta 

class Config:
    """
    Docstring for Config
    Base configuration with common settings
    """

    SECRET_KEY= os.getenv("SECRET_KEY", "dev-secret-key")
    DEBUG = False 
    TESTING = False  

    API_TITLE = "Task Management System API"
    API_VERSION = "1.0.0"

    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        seconds=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES", 60000))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        seconds=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES", 604800))
    )
    JWT_REFRESH_TOKEN_EXPIRES_LONG = timedelta(
        seconds=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES_LONG", 2592000))
    )

    BCRYPT_LOG_ROUNDS = int(os.getenv("BCRYPT_LOG_ROUNDS", 12))

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "postgresql://localhost/tms_dev"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False 
    SQLALCHEMY_ENGINE_OPTIONS= {
        "pool_size": int(os.getenv("DB_POOL_SIZE", 10)),
        "pool_recycle": int(os.getenv("DB_POOL_RECYCLE", 3600)),
        "pool_pre_ping": True, 
        "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", 20)),
        "echo": False 
    }

    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    CORS_SUPPORTS_CREDENTIALS = os.getenv("CORS_SUPPORTS_CREDENTIALS", "True").lower == "true"

    RATE_LIMIT_ENABLED= os.getenv("RATE_LIMIT_ENABLED", "True").lower() == "true"
    LOGIN_MAX_ATTEMPTS= int(os.getenv("LOGIN_MAX_ATTEMPTS", 5))
    LOGIN_WINDOW_SECONDS= int(os.getenv("LOGIN_WINDOW_SECONDS", 900))
    LOGIN_BLOCK_DURATION= int(os.getenv("LOGIN_BLOCK_DURATION", 900))

    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE = os.getenv("LOG_FILE", "logs/app.log")

    COOKIE_HTTPONLY= True
    COOKIE_SECURE= False 
    COOKIE_SAMESITE= "Strict"
    COOKIE_MAX_AGE= int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES", 604800))


class DevelopmentConfig(Config):
    """
    Docstring for DevelopmentConfig
    Dev Environment Config
    """

    DEBUG=True
    TESTING= False
    COOKIE_SECURE = False
    LOG_LEVEL = "DEBUG" 
    SQLALCHEMY_DATABASE_URI= os.getenv(
        "DATABASE_URL",
        "postgresql://localhost/tms_dev"
    )
    SQLALCHEMY_ENGINE_OPTIONS = {
        **Config.SQLALCHEMY_ENGINE_OPTIONS,
        "echo": True 
    }

class TestingConfig(Config):
    """
    Docstring for TestingConfig
    Testing env config
    """

    DEBUG=False 
    TESTING= True 
    COOKIE_SECURE = False 
    BCRYPT_LOG_ROUNDS = 4 
    RATE_LIMIT_ENABLED = False 
    
    SQLALCHEMY_DATABASE_URI= os.getenv(
        "TEST_DATABASE_URL",
        "postgresql://localhost/tms_test"
    )
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_size":2,
        "pool_pre_ping": True 
    }

class ProductionConfig(Config):
    """
    Docstring for ProductionConfig
    Production env config
    """

    DEBUG = False
    TESTING = False
    COOKIE_SECURE = True  # HTTPS only
    LOG_LEVEL = "WARNING"
    COOKIE_SECURE= True 
    SQLALCHEMY_DATABASE_URI= os.getenv("DATABASE_URL")

    @classmethod 
    def validate(cls):
        if cls.SECRET_KEY == "dev-secret-key":
            raise ValueError("SECRET_KEY must be set in prod")
        if cls.JWT_SECRET_KEY == cls.SECRET_KEY:
            raise ValueError("JWT_SECRET_KEY should be different in prod")
        if not os.getenv("DATABASE_URL"):
            raise ValueError("DATABASE_URL must be set in production")
        if "postgresql://" not in cls.SQLALCHEMY_DATABASE_URI:
            raise ValueError("DATABASE_URL must be a PostgreSQL connection string")
        

config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig
}

def get_config():
    """
    Docstring for get_config
    Get configuration based on env variable
    """

    env = os.getenv("ENV", "development").lower()
    config_class = config_by_name.get(env, DevelopmentConfig)

    if env == "production":
        config_class.validate() 

    return config_class