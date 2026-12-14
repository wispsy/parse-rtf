# parse-rtf

`parse-rtf` is a bounded, source-aware Rich Text Format (RTF 1) parser for
Python 3.14+. It has no runtime dependencies.

## Quickstart

```sh
python -m pip install parse-rtf
```

Or in a compatible [evok](https://github.com/wispsy/evok) project:

```sh
ev add parse-rtf
ev install
```

```python
from parse_rtf import loads

document = loads(r"{\rtf1\ansi Hello, {\b world}!\par}")
print(document.text)  # Hello, world!\n
```

`Document.source` preserves the exact input. `Document.root` is an immutable
syntax tree of groups, literal text, control words and symbols, hexadecimal
bytes, and opaque binary data. Every node has a `SourceSpan` with source offsets
and one-based line/column positions. `Document.text` provides a safe plain-text
projection; non-text destinations and formatting controls remain available in
the syntax tree. Non-fatal limitations are reported in `Document.diagnostics`.

The parser enforces configurable input-size, nesting, and node limits. See
[supported syntax and API](https://github.com/wispsy/parse-rtf/blob/main/docs/supported-syntax.md) and
[security boundaries](https://github.com/wispsy/parse-rtf/blob/main/docs/security.md).

See the [verification guide](https://github.com/wispsy/parse-rtf/blob/main/docs/native-toolchain.md) and [release instructions](https://github.com/wispsy/parse-rtf/blob/main/docs/releasing.md).
