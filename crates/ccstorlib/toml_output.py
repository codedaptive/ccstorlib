import json


def _key(name):
    if name and name.isascii() and all(c.isalnum() or c in "-_" for c in name):
        return name
    return _value(name)


def _value(value):
    if isinstance(value, dict):
        fields = (f"{_key(k)} = {_value(v)}" for k, v in value.items())
        return "{ " + ", ".join(fields) + " }"
    if isinstance(value, list):
        return "[" + ", ".join(map(_value, value)) + "]"
    if isinstance(value, (str, bool, int)):
        return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007F")
    raise TypeError(f"unsupported Cargo value: {type(value).__name__}")


def toml_output(tables):
    sections = []
    for name, value in tables.items():
        header = f"[{_key(name)}]"
        if isinstance(value, list):
            header = f"[{header}]"
        else:
            value = [value]
        for table in value:
            fields = [f"{_key(key)} = {_value(item)}" for key, item in table.items()]
            sections.append("\n".join([header, *fields]))
    return "\n\n".join(sections) + "\n"
