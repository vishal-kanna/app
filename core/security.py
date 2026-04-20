import re

FORBIDDEN = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "TRUNCATE"]

def is_safe_sql(sql: str) -> bool:
    sql_upper = sql.upper()
    return not any(word in sql_upper for word in FORBIDDEN)


def extract_sql(text: str) -> str:
    match = re.search(r"(SELECT.*)", text, re.IGNORECASE | re.DOTALL)
    return match.group(1).strip() if match else text