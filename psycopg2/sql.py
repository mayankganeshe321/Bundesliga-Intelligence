"""Minimal psycopg2.sql composable objects backed by pg8000 quoting rules."""


class Composable:
    def __str__(self):
        return self.as_string(None)

    def as_string(self, context):
        raise NotImplementedError

    def _iter_steps(self):
        raise NotImplementedError

    def format(self, *args):
        arg_iter = iter(args)
        result = []
        for step in self._iter_steps():
            if isinstance(step, str) and step == "{}":
                result.append(next(arg_iter))
            elif isinstance(step, str):
                result.append(SQL(step))
            else:
                result.append(step)
        return Composed(result)

    def join(self, iterable):
        parts = []
        for index, item in enumerate(iterable):
            if index:
                parts.append(SQL(", "))
            parts.append(item)
        return Composed(parts)


class SQL(Composable):
    def __init__(self, string):
        self.string = string

    def as_string(self, context):
        return self.string

    def _iter_steps(self):
        parts = self.string.split("{}")
        steps = []
        for index, part in enumerate(parts):
            if index:
                steps.append("{}")
            if part:
                steps.append(part)
        return steps


class Identifier(Composable):
    def __init__(self, *strings):
        self.strings = strings

    def as_string(self, context):
        return ", ".join(
            '"' + part.replace('"', '""') + '"' for part in self.strings
        )

    def _iter_steps(self):
        return [self.as_string(None)]


class Literal(Composable):
    def __init__(self, value):
        self.value = value

    def as_string(self, context):
        if self.value is None:
            return "NULL"
        if isinstance(self.value, bool):
            return "TRUE" if self.value else "FALSE"
        if isinstance(self.value, (int, float)):
            return str(self.value)
        escaped = str(self.value).replace("'", "''")
        return "'" + escaped + "'"

    def _iter_steps(self):
        return [self.as_string(None)]


class Composed(Composable):
    def __init__(self, seq):
        self.seq = [
            SQL(item) if isinstance(item, str) else item for item in seq
        ]

    def as_string(self, context):
        return "".join(
            item.as_string(context) if isinstance(item, Composable) else str(item)
            for item in self.seq
        )

    def _iter_steps(self):
        steps = []
        for item in self.seq:
            if isinstance(item, Composable):
                steps.extend(item._iter_steps())
            else:
                steps.append(item)
        return steps
