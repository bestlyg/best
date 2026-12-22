"""Portable path globs. A double star is special only as an entire segment."""


def _match(values, tokens, star, equal):
    i = j = start = 0
    wildcard = -1
    while i < len(values):
        if j < len(tokens) and tokens[j] == star:
            wildcard, start = j, i
            j += 1
        elif j < len(tokens) and equal(values[i], tokens[j]):
            i += 1
            j += 1
        elif wildcard >= 0:
            start += 1
            i, j = start, wildcard + 1
        else:
            return False
    return all(t == star for t in tokens[j:])


def matches(path: str, glob: str) -> bool:
    if glob == "**/*":
        return True

    def component(name, pattern):
        return _match(name, pattern, "*", lambda char, t: t == "?" or char == t)

    return _match(path.split("/"), glob.split("/"), "**", component)
