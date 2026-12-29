"""A small JSON schema check: type, required, enum, properties, items, additionalProperties, minimum."""

_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None),
          "integer": int, "number": (int, float)}


def _is(value, kind):
    if kind in ("integer", "number") and isinstance(value, bool):  # True is an int in Python, not in JSON
        return False
    return isinstance(value, _TYPES[kind])


def validate(instance, schema, path="$"):
    """The problems found, as "path: what is wrong"; an empty list when the instance fits."""
    kinds = schema.get("type")
    if kinds:
        kinds = [kinds] if isinstance(kinds, str) else kinds
        if not any(_is(instance, kind) for kind in kinds):
            return [f"{path}: expected {' or '.join(kinds)}, got {type(instance).__name__}"]
    errors = []
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} is not one of {schema['enum']}")
    if "minimum" in schema and _is(instance, "number") and instance < schema["minimum"]:
        errors.append(f"{path}: {instance} is below {schema['minimum']}")
    if isinstance(instance, dict):
        errors += [f"{path}: '{name}' is missing" for name in schema.get("required", []) if name not in instance]
        known = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for name, value in instance.items():
            if name in known:
                errors += validate(value, known[name], f"{path}.{name}")
            elif extra is False:
                errors.append(f"{path}: '{name}' is not a known field")
            elif isinstance(extra, dict):
                errors += validate(value, extra, f"{path}.{name}")
    if isinstance(instance, list) and "items" in schema:
        for at, value in enumerate(instance):
            errors += validate(value, schema["items"], f"{path}[{at}]")
    return errors
