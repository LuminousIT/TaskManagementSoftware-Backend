import os 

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

    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    CORS_SUPPORTS_CREDENTIALS = os.getenv("CORS_SUPPORTS_CREDENTIALS", "True").lower == "true"

    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE = os.getenv("LOG_FILE", "logs/app.log")


class DevelopmentConfig(Config):
    """
    Docstring for DevelopmentConfig
    Dev Environment Config
    """

    DEBUG=True
    TESTING= False
    COOKIE_SECURE = False
    LOG_LEVEL = "DEBUG" 

class TestingConfig(Config):
    """
    Docstring for TestingConfig
    Testing env config
    """

    DEBUG=False 
    TESTING= True 
    COOKIE_SECURE = False 
    BCRYPT_LOG_ROUNDS = 4 

class ProductionConfig(Config):
    """
    Docstring for ProductionConfig
    Production env config
    """

    DEBUG = False
    TESTING = False
    COOKIE_SECURE = True  # HTTPS only
    LOG_LEVEL = "WARNING"

    @classmethod 
    def validate(cls):
        if cls.SECRET_KEY == "dev-secret-key":
            raise ValueError("SECRET_KEY must be set in prod")
        if cls.JWT_SECRET_KEY == cls.SECRET_KEY:
            raise ValueError("JWT_SECRET_KEY should be different in prod")
        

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