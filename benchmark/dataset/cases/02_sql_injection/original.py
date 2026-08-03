def get_user_by_name(conn, name):
    query = "SELECT * FROM users WHERE name = %s"
    cursor = conn.cursor()
    cursor.execute(query, (name,))
    return cursor.fetchone()
