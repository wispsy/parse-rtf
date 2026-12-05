# Supported syntax and API

`parse_rtf.loads(source, *, limits=None)` parses a Python `str` containing one
RTF 1 root group and returns an immutable `Document`. `parse` is an alias.
Malformed syntax, an unsupported RTF version, or a resource-limit breach raises
`ParseError`, which exposes a stable `code` and a source `span`.

The syntax tree retains nested groups, formatting/control words, control
symbols, literal source text, `\'hh` byte escapes, and opaque `\binN` payloads.
The plain-text projection handles escaped braces and backslashes, common
typographic symbols, `\par`, `\line`, `\tab`, `\uN` with scoped `\ucN`
fallback skipping, and `\ansicpgN`/`\cpgN` byte decoding. Windows-1252 is the
default code page. Unicode surrogate pairs are combined; unmatched surrogates
become U+FFFD.

Formatting values are preserved as syntax, not rendered. This package does not
interpret font tables, color tables, layout, images, or object payloads.
Known non-text destinations are retained in the tree and omitted from
`Document.text`; unknown starred destinations are also omitted and reported
with a diagnostic. Unknown controls are preserved and ignored by text
projection. If a Python codec is unavailable for a declared code page, the
projection uses Windows-1252 and reports a diagnostic. Invalid byte sequences
are replaced and reported.

`Limits` defaults to 10,000,000 input characters, 128 nested groups, and
1,000,000 syntax nodes. Supply a `Limits` instance to tighten or adjust these
bounds. Limits must be positive integers.

The string input representation means `\binN` counts Python string
characters, not original encoded file bytes. For byte-exact binary processing,
retain and separately manage the original encoded file; `parse-rtf` treats
binary payloads as opaque source characters.
