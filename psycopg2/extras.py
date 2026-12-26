"""Minimal psycopg2.extras.execute_values backed by pg8000 parameter binding."""


def execute_values(cur, sql, argslist, template=None, page_size=100, fetch=False):
    from .sql import Composable

    query = sql.as_string(None) if isinstance(sql, Composable) else str(sql)
    argslist = list(argslist)
    if not argslist:
        return []

    width = len(argslist[0])
    if template is None:
        template = "(" + ", ".join(["%s"] * width) + ")"
    results = []
    for start in range(0, len(argslist), page_size):
        page = argslist[start:start + page_size]
        flat = [value for record in page for value in record]
        page_query = query.replace(
            "%s", ", ".join([template] * len(page)), 1
        )
        cur.execute(page_query, flat)
        if fetch:
            results.extend(cur.fetchall())
    return results if fetch else None
