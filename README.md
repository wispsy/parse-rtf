<table>
  <tr>
    <td valign="middle">
      <img src="https://raw.githubusercontent.com/wispsy/parse-rtf/main/docs/assets/parse-rtf-avatar.png" width="75" alt="parse-rtf mark" />
    </td>
    <td valign="middle">
      <h1>parse-rtf</h1>
      <a href="https://github.com/wispsy/parse-rtf/commits/main/"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fapi.github.com%2Frepos%2Fwispsy%2Fparse-rtf%2Fcommits%2Fmain%2Fstatus&amp;query=%24.statuses%5B%3F(%40.context%3D%3D%22Private%20runner%20qualification%22)%5D.state&amp;label=CI%20%F0%9F%8D%91" alt="CI 🍑" /></a>
      <a href="https://pypi.org/project/parse-rtf/"><img src="https://img.shields.io/pypi/v/parse-rtf?label=pypi" alt="pypi" /></a>
      <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.14%2B-blue" alt="python 3.14+" /></a>
    </td>
  </tr>
</table>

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

Run the [Evok](https://github.com/wispsy/evok) development profile using the
[verification guide](https://github.com/wispsy/parse-rtf/blob/main/docs/native-toolchain.md).
See the [release instructions](https://github.com/wispsy/parse-rtf/blob/main/docs/releasing.md).
