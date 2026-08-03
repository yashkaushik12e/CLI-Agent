import os

SAFE_DIR = "/var/app/uploads"

def read_upload(filename):
    safe_name = os.path.basename(filename)
    path = os.path.join(SAFE_DIR, safe_name)
    with open(path) as f:
        return f.read()
