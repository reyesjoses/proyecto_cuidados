import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = "clave-simple"  # cámbiala en producción
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(BASE_DIR, "cuidados.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
