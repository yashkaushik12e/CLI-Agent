def connect_to_db():
    password = "admin123"
    return Database.connect(password=password)
