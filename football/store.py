import os
from functools import lru_cache
from pymongo import MongoClient


@lru_cache
def db():
    return MongoClient(os.getenv("MONGO_URI", "mongodb://mongo:27017"),
                       serverSelectionTimeoutMS=5000).football
