<table>
  <tr>
    <td valign="middle">
      <img src="docs/assets/parse-rtf-avatar.png" width="75" alt="parse-rtf mark" />
    </td>
    <td valign="middle">
      <h1>parse-rtf</h1>
      <a href="docs/native-toolchain.md"><img src="https://img.shields.io/badge/CI%20%F0%9F%8D%91-self--hosted-lightgrey" alt="CI 🍑: self-hosted" /></a>
      <a href="https://pypi.org/project/parse-rtf/"><img src="https://img.shields.io/pypi/v/parse-rtf" alt="PyPI version" /></a>
      <a href="#quickstart"><img src="https://img.shields.io/badge/Python-3.14%2B-blue" alt="Python 3.14+" /></a>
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
[supported syntax and API](docs/supported-syntax.md) and
[security boundaries](docs/security.md).

See the [verification guide](docs/native-toolchain.md) and [release instructions](docs/releasing.md).
