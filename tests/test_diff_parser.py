from reviewer.diff_parser import parse_diff

SAMPLE_DIFF = """diff --git a/app.py b/app.py
index 83db48f..bfef456 100644
--- a/app.py
+++ b/app.py
@@ -10,5 +10,5 @@ def get_user(user_id):
     return db.query(user_id)
 
 def delete_user(user_id):
-    if user_id:
+    if user_id is not None:
         db.delete(user_id)
"""


def test_parse_diff_basic():
    hunks = parse_diff(SAMPLE_DIFF)
    assert len(hunks) == 1

    hunk = hunks[0]
    assert hunk.file_path == "app.py"
    assert "    if user_id is not None:" in hunk.added_lines
    assert "    if user_id:" in hunk.removed_lines
    assert len(hunk.changed_line_numbers) == 1


def test_parse_diff_empty():
    assert parse_diff("") == []
