from flask_sqlalchemy import SQLAlchemy 
from sqlalchemy.orm import DeclarativeBase 

class Base(DeclarativeBase):
    """Base class for all models"""
    pass 

db = SQLAlchemy(model_class=Base)

def init_db(app):
    """
    Docstring for init_db
    
    :param app: Description
    """
    db.init_app(app)

    with app.app_context():
        app.logger.info("Database initialized successfully")


def get_or_create(model, defaults=None, **kwargs):
    """
    Docstring for get_or_create
    
    :param model: Description
    :param defaults: Description
    :param kwargs: Description
    """
    instance = db.session.query(model).filter_by(**kwargs).first()
    if instance:
        return instance, False 
    
    params = {**kwargs, **(defaults or {})}
    instance = model(**params)
    db.session.add(instance)
    return instance, True 

def commit_or_rollback():
    """
    Docstring for commit_or_rollback
    """

    try:
        db.session.commit()
        return True
    except Exception as e:
        db.session.rollback()
        raise e