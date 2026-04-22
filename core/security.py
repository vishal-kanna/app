import re

# Word-boundary match prevents false positives like "updated_at" triggering UPDATE
FORBIDDEN = r'\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|EXEC|EXECUTE|CREATE|GRANT|REVOKE|MERGE|REPLACE|CALL)\b'


def is_safe_sql(sql: str) -> bool:
    return not re.search(FORBIDDEN, sql, re.IGNORECASE)


def extract_sql(text: str) -> str:
    match = re.search(r"(SELECT.*)", text, re.IGNORECASE | re.DOTALL)
    return match.group(1).strip() if match else text