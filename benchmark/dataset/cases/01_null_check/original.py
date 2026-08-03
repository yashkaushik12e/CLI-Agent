def get_user(user_id):
    return db.query(user_id)

def delete_user(user_id):
    if user_id:
        db.delete(user_id)
