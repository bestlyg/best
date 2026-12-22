// Match Unicode code points within a component and whole components for **.
function match(
  values: string[],
  tokens: string[],
  star: string,
  equal: (value: string, token: string) => boolean,
) {
  let i = 0,
    j = 0,
    start = 0,
    wildcard = -1;
  while (i < values.length) {
    if (tokens[j] === star) {
      wildcard = j++;
      start = i;
    } else if (j < tokens.length && equal(values[i], tokens[j])) {
      i++;
      j++;
    } else if (wildcard >= 0) {
      i = ++start;
      j = wildcard + 1;
    } else return false;
  }
  return tokens.slice(j).every((t) => t === star);
}
export function matches(path: string, glob: string) {
  if (glob === "**/*") return true;
  return match(path.split("/"), glob.split("/"), "**", (name, pattern) =>
    match([...name], [...pattern], "*", (char, t) => t === "?" || char === t),
  );
}
