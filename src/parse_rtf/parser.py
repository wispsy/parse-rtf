"""Parsing and safe text projection for Rich Text Format."""

from __future__ import annotations

from array import array
from bisect import bisect_right
import codecs
from dataclasses import dataclass
from typing import TypeAlias


@dataclass(frozen=True, slots=True)
class SourceSpan:
    """A half-open source range with one-based line and column locations."""

    start: int
    end: int
    start_line: int
    start_column: int
    end_line: int
    end_column: int


@dataclass(frozen=True, slots=True)
class Text:
    """Literal source text inside an RTF group."""

    value: str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class ControlWord:
    """An RTF control word, with its optional signed decimal parameter."""

    name: str
    parameter: int | None
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class ControlSymbol:
    """An RTF control symbol such as ``\\\\``, ``\\{`` or ``\\~``."""

    symbol: str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class HexByte:
    """A byte encoded using an RTF ``\\'hh`` escape."""

    value: int
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class BinaryData:
    """Opaque data consumed by an RTF ``\\binN`` control word."""

    value: str
    span: SourceSpan


Node: TypeAlias = "Text | ControlWord | ControlSymbol | HexByte | BinaryData | Group"


@dataclass(frozen=True, slots=True)
class Group:
    """A brace-delimited RTF group whose children retain their source order."""

    children: tuple[Node, ...]
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """A non-fatal unsupported or malformed-content diagnostic."""

    code: str
    message: str
    span: SourceSpan


class ParseError(ValueError):
    """An RTF syntax, version, or resource-limit error."""

    def __init__(self, code: str, message: str, span: SourceSpan) -> None:
        self.code = code
        self.message = message
        self.span = span
        super().__init__(
            f"{message} at line {span.start_line}, column {span.start_column}"
        )


@dataclass(frozen=True, slots=True)
class Limits:
    """Resource bounds applied while parsing an RTF source string."""

    max_input_chars: int = 10_000_000
    max_nesting: int = 128
    max_nodes: int = 1_000_000

    def __post_init__(self) -> None:
        for name, value in (
            ("max_input_chars", self.max_input_chars),
            ("max_nesting", self.max_nesting),
            ("max_nodes", self.max_nodes),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")


@dataclass(frozen=True, slots=True)
class Document:
    """A parsed RTF document with its original source, syntax tree, and text.

    Formatting and control structure remain available in :attr:`root`.
    :attr:`text` is a safe, best-effort plain-text projection. It does not
    evaluate fields, load objects, or fetch external resources.
    """

    source: str
    root: Group
    text: str
    diagnostics: tuple[Diagnostic, ...]


class _Locations:
    def __init__(self, source: str) -> None:
        self.length = len(source)
        self.line_starts = array("Q", [0])
        self.line_starts.extend(
            index + 1 for index, character in enumerate(source) if character == "\n"
        )

    def span(self, start: int, end: int) -> SourceSpan:
        start = min(max(start, 0), self.length)
        end = min(max(end, start), self.length)
        start_line_index = bisect_right(self.line_starts, start) - 1
        end_line_index = bisect_right(self.line_starts, end) - 1
        return SourceSpan(
            start=start,
            end=end,
            start_line=start_line_index + 1,
            start_column=start - self.line_starts[start_line_index] + 1,
            end_line=end_line_index + 1,
            end_column=end - self.line_starts[end_line_index] + 1,
        )


@dataclass(slots=True)
class _Frame:
    start: int
    children: list[Node]


_KNOWN_DESTINATIONS = frozenset(
    {
        "annotation",
        "atnauthor",
        "author",
        "colortbl",
        "comment",
        "doccomm",
        "filetbl",
        "fldinst",
        "fonttbl",
        "objalias",
        "objclass",
        "objdata",
        "objname",
        "footer",
        "footerf",
        "footerl",
        "footerr",
        "footnote",
        "header",
        "headerf",
        "headerl",
        "headerr",
        "info",
        "listoverridetable",
        "listtable",
        "object",
        "pict",
        "revtbl",
        "stylesheet",
        "themedata",
        "xmlattrname",
        "xmlattrvalue",
        "xmlclose",
        "xmlname",
        "xmlopen",
        "xmltext",
    }
)

_TEXT_CONTROLS = {
    "emdash": "\u2014",
    "endash": "\u2013",
    "bullet": "\u2022",
    "lquote": "\u2018",
    "rquote": "\u2019",
    "ldblquote": "\u201c",
    "rdblquote": "\u201d",
    "tab": "\t",
    "line": "\n",
    "par": "\n",
}


class _Parser:
    def __init__(self, source: str, limits: Limits) -> None:
        self.source = source
        self.limits = limits
        self.locations = _Locations(source)
        self.node_count = 0

    def error(
        self, code: str, message: str, start: int, end: int | None = None
    ) -> ParseError:
        return ParseError(
            code,
            message,
            self.locations.span(
                start, min(len(self.source), start + 1 if end is None else end)
            ),
        )

    def add(self, children: list[Node], node: Node) -> None:
        self.node_count += 1
        if self.node_count > self.limits.max_nodes:
            raise self.error(
                "node-limit-exceeded",
                f"RTF exceeds the {self.limits.max_nodes}-node limit",
                node.span.start,
                node.span.end,
            )
        children.append(node)

    def parse_tree(self) -> Group:
        if len(self.source) > self.limits.max_input_chars:
            raise self.error(
                "input-limit-exceeded",
                f"RTF exceeds the {self.limits.max_input_chars}-character limit",
                0,
            )

        frames: list[_Frame] = []
        roots: list[Group] = []
        index = 0
        while index < len(self.source):
            character = self.source[index]
            if character == "{":
                if len(frames) >= self.limits.max_nesting:
                    raise self.error(
                        "nesting-limit-exceeded",
                        f"RTF exceeds the {self.limits.max_nesting}-group nesting limit",
                        index,
                    )
                self.node_count += 1
                if self.node_count > self.limits.max_nodes:
                    raise self.error(
                        "node-limit-exceeded",
                        f"RTF exceeds the {self.limits.max_nodes}-node limit",
                        index,
                    )
                frames.append(_Frame(index, []))
                index += 1
                continue

            if character == "}":
                if not frames:
                    raise self.error("unexpected-close", "Unexpected closing brace", index)
                frame = frames.pop()
                group = Group(
                    tuple(frame.children), self.locations.span(frame.start, index + 1)
                )
                if frames:
                    frames[-1].children.append(group)
                else:
                    roots.append(group)
                index += 1
                continue

            if not frames:
                if character in " \t\r\n":
                    index += 1
                    continue
                raise self.error(
                    "content-outside-group", "Content outside the RTF group", index
                )

            if character != "\\":
                end = index + 1
                while end < len(self.source) and self.source[end] not in "{}\\":
                    end += 1
                self.add(
                    frames[-1].children,
                    Text(self.source[index:end], self.locations.span(index, end)),
                )
                index = end
                continue

            token_start = index
            index += 1
            if index >= len(self.source):
                raise self.error("trailing-escape", "Trailing backslash in RTF", token_start)

            if self.source[index] == "'":
                if index + 2 >= len(self.source):
                    raise self.error(
                        "invalid-hex-escape", "Incomplete hexadecimal byte escape", token_start
                    )
                digits = self.source[index + 1 : index + 3]
                if any(character not in "0123456789abcdefABCDEF" for character in digits):
                    raise self.error(
                        "invalid-hex-escape",
                        f"Invalid hexadecimal byte escape {digits!r}",
                        token_start,
                        index + 3,
                    )
                value = int(digits, 16)
                end = index + 3
                self.add(
                    frames[-1].children,
                    HexByte(value, self.locations.span(token_start, end)),
                )
                index = end
                continue

            if self.source[index].isascii() and self.source[index].isalpha():
                name_start = index
                while (
                    index < len(self.source)
                    and self.source[index].isascii()
                    and self.source[index].isalpha()
                ):
                    index += 1
                name = self.source[name_start:index]
                sign_start = index
                if index < len(self.source) and self.source[index] == "-":
                    if (
                        index + 1 < len(self.source)
                        and self.source[index + 1].isascii()
                        and self.source[index + 1].isdigit()
                    ):
                        index += 1
                digit_start = index
                while (
                    index < len(self.source)
                    and self.source[index].isascii()
                    and self.source[index].isdigit()
                ):
                    index += 1
                digits = self.source[digit_start:index]
                parameter: int | None = None
                if digits:
                    if len(digits) > 10:
                        raise self.error(
                            "invalid-parameter",
                            "Control-word parameter exceeds the supported integer range",
                            token_start,
                            index,
                        )
                    try:
                        parameter = int(self.source[sign_start:index], 10)
                    except ValueError as error:
                        raise self.error(
                            "invalid-parameter",
                            "Invalid control-word parameter",
                            token_start,
                            index,
                        ) from error

                if index < len(self.source) and self.source[index] == " ":
                    index += 1
                control = ControlWord(
                    name, parameter, self.locations.span(token_start, index)
                )
                self.add(frames[-1].children, control)

                if name.lower() == "bin":
                    if parameter is None or parameter < 0:
                        raise self.error(
                            "invalid-binary-length",
                            "\\bin requires a non-negative length",
                            token_start,
                            index,
                        )
                    binary_end = index + parameter
                    if binary_end > len(self.source):
                        raise self.error(
                            "truncated-binary-data",
                            "\\bin length extends beyond the end of the source",
                            token_start,
                            len(self.source),
                        )
                    if parameter:
                        self.add(
                            frames[-1].children,
                            BinaryData(
                                self.source[index:binary_end],
                                self.locations.span(index, binary_end),
                            ),
                        )
                    index = binary_end
                continue

            symbol = self.source[index]
            index += 1
            self.add(
                frames[-1].children,
                ControlSymbol(symbol, self.locations.span(token_start, index)),
            )

        if frames:
            frame = frames[-1]
            raise self.error("unclosed-group", "Unclosed RTF group", frame.start)
        if len(roots) != 1:
            raise self.error("invalid-root", "RTF must contain exactly one root group", 0)
        root = roots[0]
        first = next(
            (node for node in root.children if not isinstance(node, Text) or node.value.strip()),
            None,
        )
        if not isinstance(first, ControlWord) or first.name.lower() != "rtf":
            raise self.error(
                "missing-rtf-header",
                "Root group must begin with an RTF header",
                root.span.start,
            )
        if first.parameter != 1:
            raise self.error(
                "unsupported-version",
                f"Unsupported RTF version {first.parameter!r}; only RTF 1 is supported",
                first.span.start,
                first.span.end,
            )
        return root


@dataclass(slots=True)
class _TextState:
    codepage: int = 1252
    unicode_fallback: int = 1
    fallback_to_skip: int = 0

    def copy(self) -> _TextState:
        return _TextState(self.codepage, self.unicode_fallback, self.fallback_to_skip)


class _TextProjector:
    def __init__(self) -> None:
        self.output: list[str] = []
        self.diagnostics: list[Diagnostic] = []
        self.reported_codepages: set[int] = set()

    def diagnose(self, code: str, message: str, span: SourceSpan) -> None:
        self.diagnostics.append(Diagnostic(code, message, span))

    def emit(self, value: str, state: _TextState) -> None:
        if not value:
            return
        if state.fallback_to_skip:
            skipped = min(state.fallback_to_skip, len(value))
            state.fallback_to_skip -= skipped
            value = value[skipped:]
        if value:
            self.output.append(value)

    def codec(self, codepage: int, span: SourceSpan) -> str:
        codec = "utf-8" if codepage == 65001 else f"cp{codepage}"
        try:
            return codecs.lookup(codec).name
        except LookupError:
            if codepage not in self.reported_codepages:
                self.reported_codepages.add(codepage)
                self.diagnose(
                    "unsupported-codepage",
                    f"Python does not provide a codec for RTF code page {codepage}; "
                    "Windows-1252 is used for text projection",
                    span,
                )
            return "cp1252"

    def decode_hex(self, nodes: list[HexByte], state: _TextState) -> None:
        if not nodes:
            return
        codec = self.codec(state.codepage, nodes[0].span)
        data = bytes(node.value for node in nodes)
        try:
            decoded = data.decode(codec)
        except UnicodeDecodeError:
            decoded = data.decode(codec, errors="replace")
            self.diagnose(
                "invalid-encoded-text",
                f"Hexadecimal bytes are not valid {codec} text; "
                "replacement characters were inserted",
                self._cover(nodes[0].span, nodes[-1].span),
            )
        self.emit(decoded, state)

    @staticmethod
    def _cover(first: SourceSpan, last: SourceSpan) -> SourceSpan:
        return SourceSpan(
            first.start,
            last.end,
            first.start_line,
            first.start_column,
            last.end_line,
            last.end_column,
        )

    @staticmethod
    def _first_content(children: tuple[Node, ...]) -> tuple[int, Node] | None:
        for index, node in enumerate(children):
            if isinstance(node, Text) and not node.value.strip():
                continue
            return index, node
        return None

    def project_group(self, group: Group, inherited: _TextState) -> None:
        state = inherited.copy()
        first = self._first_content(group.children)
        skip_through = -1

        if first is not None:
            index, node = first
            destination: str | None = None
            destination_node: Node = node
            if isinstance(node, ControlWord) and node.name.lower() in _KNOWN_DESTINATIONS:
                destination = node.name.lower()
            elif isinstance(node, ControlSymbol) and node.symbol == "*":
                next_content = self._first_content(group.children[index + 1 :])
                if next_content is not None:
                    next_index, next_node = next_content
                    if isinstance(next_node, ControlWord):
                        destination = next_node.name.lower()
                        destination_node = next_node
                        skip_through = index + 1 + next_index
            if destination is not None:
                if destination in _KNOWN_DESTINATIONS:
                    self.diagnose(
                        "destination-skipped",
                        f"RTF {destination!r} destination is retained in the syntax tree "
                        "but omitted from plain text",
                        destination_node.span,
                    )
                    return
                self.diagnose(
                    "unsupported-destination",
                    f"Unknown starred destination {destination!r} is omitted from plain text",
                    destination_node.span,
                )
                return

        pending_hex: list[HexByte] = []

        def flush_hex() -> None:
            if pending_hex:
                self.decode_hex(pending_hex, state)
                pending_hex.clear()

        for index, node in enumerate(group.children):
            if index <= skip_through:
                continue
            if isinstance(node, Group):
                flush_hex()
                self.project_group(node, state)
                continue
            if isinstance(node, HexByte):
                pending_hex.append(node)
                continue

            flush_hex()
            if isinstance(node, Text):
                self.emit(node.value.replace("\r", "").replace("\n", ""), state)
            elif isinstance(node, BinaryData):
                continue
            elif isinstance(node, ControlSymbol):
                value = {
                    "\\": "\\",
                    "{": "{",
                    "}": "}",
                    "~": "\u00a0",
                    "_": "\u2011",
                    "-": "\u00ad",
                }.get(node.symbol, "")
                self.emit(value, state)
            elif isinstance(node, ControlWord):
                name = node.name.lower()
                if name == "uc":
                    if node.parameter is None or node.parameter < 0:
                        raise ParseError(
                            "invalid-unicode-fallback",
                            "\\uc requires a non-negative value",
                            node.span,
                        )
                    state.unicode_fallback = node.parameter
                elif name == "u":
                    if node.parameter is None or not -32768 <= node.parameter <= 32767:
                        raise ParseError(
                            "invalid-unicode-escape",
                            "\\u requires a signed 16-bit value",
                            node.span,
                        )
                    self.emit(chr(node.parameter & 0xFFFF), state)
                    state.fallback_to_skip = state.unicode_fallback
                elif name in {"ansicpg", "cpg"}:
                    if node.parameter is None or node.parameter < 1:
                        raise ParseError(
                            "invalid-codepage",
                            f"\\{name} requires a positive code page",
                            node.span,
                        )
                    state.codepage = node.parameter
                    self.codec(state.codepage, node.span)
                elif name in {"par", "line", "tab", "emdash", "endash", "bullet",
                              "lquote", "rquote", "ldblquote", "rdblquote"}:
                    self.emit(_TEXT_CONTROLS[name], state)

        flush_hex()


def loads(source: str, *, limits: Limits | None = None) -> Document:
    """Parse an RTF 1 source string into a source-aware :class:`Document`.

    The input is a Python string. Hexadecimal byte escapes are decoded using
    the active ``\\ansicpgN`` value (Windows-1252 by default). Malformed
    syntax and exceeded resource limits raise :class:`ParseError`.
    """

    if not isinstance(source, str):
        raise TypeError("RTF source must be a str")
    parser = _Parser(source, limits or Limits())
    root = parser.parse_tree()
    projector = _TextProjector()
    projector.project_group(root, _TextState())
    return Document(
        source,
        root,
        _join_surrogates("".join(projector.output)),
        tuple(projector.diagnostics),
    )


def parse(source: str, *, limits: Limits | None = None) -> Document:
    """Alias for :func:`loads`."""

    return loads(source, limits=limits)


def _join_surrogates(value: str) -> str:
    result: list[str] = []
    index = 0
    while index < len(value):
        codepoint = ord(value[index])
        if 0xD800 <= codepoint <= 0xDBFF and index + 1 < len(value):
            low = ord(value[index + 1])
            if 0xDC00 <= low <= 0xDFFF:
                result.append(chr(0x10000 + ((codepoint - 0xD800) << 10) + low - 0xDC00))
                index += 2
                continue
        result.append("\ufffd" if 0xD800 <= codepoint <= 0xDFFF else value[index])
        index += 1
    return "".join(result)
