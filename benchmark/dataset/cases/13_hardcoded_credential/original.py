import os

def connect_to_db():
    password = os.environ["DB_PASSWORD"]
    return Database.connect(password=password)
