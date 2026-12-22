"""Compile Pydantic object fields to named command-line options."""

import argparse
import json
import math
import re


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # Host applications must neither exit nor print untrusted arguments.
        raise ValueError("Invalid command input")


def _kind(field):
    # Optional fields may be represented by a nullable union.
    types = {v.get("type") for v in field.get("anyOf", [field])} - {"null"}
    return types.pop() if len(types) == 1 else None


def _number(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Non-finite JSON number")
    return number


def _decode(value, kind):
    if not isinstance(value, str) or kind == "string":
        return value
    if kind in ("number", "integer", "boolean", "object", "array") or value.startswith(
        ("{", "[")
    ):
        decoded = json.loads(value, parse_float=_number, parse_constant=_number)
        if kind in ("number", "integer") and type(decoded) not in (int, float):
            raise ValueError("Expected a numeric option")
        return decoded
    return value


def command_parser(name, schema, positionals, file_input, file_output):
    if schema.get("type") != "object" or "properties" not in schema:
        raise TypeError("Command input must declare named object fields")
    parser = _Parser(
        prog=name,
        add_help=False,
        allow_abbrev=False,
        argument_default=argparse.SUPPRESS,
    )
    fields = {}
    for key, field in schema["properties"].items():
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]*", key) or key.startswith("no-"):
            raise ValueError("Invalid command option name")
        kind = _kind(field)
        if kind == "boolean":
            for prefix, value in (("", True), ("no-", False)):
                parser.add_argument(
                    "--" + prefix + key, dest=key, action="append_const", const=value
                )
        else:
            parser.add_argument("--" + key, dest=key, action="append")
        if kind == "array":
            array = next(
                v for v in field.get("anyOf", [field]) if v.get("type") == "array"
            )
            fields[key] = True, _kind(array.get("items", {}))
        else:
            fields[key] = False, kind

    file_fields = [key for key in (file_input, file_output) if key is not None]
    keys = [*positionals, *file_fields]
    if (
        len(set(keys)) != len(keys)
        or any(
            key not in fields
            or (
                fields[key][0]
                and (
                    not positionals
                    or key != positionals[-1]
                    or fields[key][1] != "string"
                )
            )
            or fields[key][1] == "boolean"
            for key in keys
        )
        or any(fields[k][1] != "string" for k in file_fields)
    ):
        raise ValueError("Invalid positional or file field")
    if positionals:
        parser.add_argument("_positional", nargs="*")

    def parse(args, file=None):
        # Like node:util.parseArgs, require --key=-1 for negative values.
        if any(re.match(r"^-[0-9.]", arg) or arg == "--" for arg in args):
            raise ValueError("Ambiguous command option")
        values = vars(
            parser.parse_intermixed_args(args)
            if positionals
            else parser.parse_args(args)
        )
        rest = values.pop("_positional", [])
        if len(rest) > len(positionals) and (
            not positionals or not fields[positionals[-1]][0]
        ):
            raise ValueError("Too many positional arguments")
        for key, value in zip(positionals, rest):
            if key in values:
                raise ValueError("Duplicate argument")
            values[key] = rest[len(positionals) - 1 :] if fields[key][0] else [value]
        if file_input in values:
            if file is None:
                raise ValueError("Missing file")
            values[file_input] = [file]
        elif file is not None:
            raise ValueError("Unexpected file")
        result = {}
        for key, items in values.items():
            multiple, kind = fields[key]
            if not multiple and len(items) != 1:
                raise ValueError("Repeated command option")
            result[key] = (
                [_decode(v, kind) for v in items]
                if multiple
                else _decode(items[0], kind)
            )
        return result

    return parse
