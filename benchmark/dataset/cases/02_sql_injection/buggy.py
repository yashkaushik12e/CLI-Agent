def get_user_by_name(conn, name):
    query = "SELECT * FROM users WHERE name = '" + name + "'"
    cursor = conn.cursor()
    cursor.execute(query)
    return cursor.fetchone()
