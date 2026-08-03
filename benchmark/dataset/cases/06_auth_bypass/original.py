def delete_post(user, post):
    if user.id != post.owner_id and not user.is_admin:
        raise PermissionError("not allowed")
    post.delete()
