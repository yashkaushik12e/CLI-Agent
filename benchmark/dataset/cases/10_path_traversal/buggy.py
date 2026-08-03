import os

SAFE_DIR = "/var/app/uploads"

def read_upload(filename):
    path = os.path.join(SAFE_DIR, filename)
    with open(path) as f:
        return f.read()
