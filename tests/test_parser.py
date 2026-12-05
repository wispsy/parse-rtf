from __future__ import annotations

from pathlib import Path

import pytest

from parse_rtf import (
    BinaryData,
    ControlWord,
    Group,
    HexByte,
    Limits,
    ParseError,
    loads,
    parse,
)

FIXTURES = Path(__file__).parent / "fixtures"


def test_loads_preserves_source_structure_and_locations() -> None:
    source = (FIXTURES / "basic.rtf").read_text(encoding="ascii")

    document = loads(source)

    assert document.source == source
    assert document.root.span.start == 0
    assert source[document.root.span.start : document.root.span.end].endswith("}")
    assert document.root.span.end < len(source)
    assert document.root.span.start_line == 1
    assert any(
        isinstance(child, ControlWord) and child.name == "b"
        for node in document.root.children
        if isinstance(node, Group)
        for child in node.children
    )
    assert document.text == "Hello, world!\nSecond line."


def test_parse_is_an_alias_for_loads() -> None:
    assert parse(r"{\rtf1 text}").text == "text"


def test_escaped_characters_and_hex_bytes_use_declared_codepage() -> None:
    document = loads(r"{\rtf1\ansi\ansicpg1252 Caf\'e9 \{safe\}\\}")

    assert document.text == "Café {safe}\\"
    assert any(isinstance(node, HexByte) for node in document.root.children)


def test_codepage_fixture() -> None:
    source = (FIXTURES / "codepage.rtf").read_text(encoding="ascii")

    assert loads(source).text == "Café"


def test_unicode_fallback_and_surrogate_pairs() -> None:
    document = loads(r"{\rtf1\uc1 A \u233? \u-10179?\u-8704?}")

    assert document.text == "A é 😀"


def test_unicode_fallback_setting_is_group_scoped() -> None:
    document = loads(r"{\rtf1\uc1 A{\uc0\u233}?\u233?}")

    assert document.text == "Aé?é"


def test_unicode_fallback_counts_multibyte_codepage_characters() -> None:
    document = loads(r"{\rtf1\ansi\ansicpg932\uc1\u12354\'82\'a0Z}")

    assert document.text == "あZ"


def test_control_words_create_common_text_structure() -> None:
    assert loads(r"{\rtf1 first\par second\line third\tab end}").text == (
        "first\nsecond\nthird\tend"
    )


def test_unknown_controls_are_ignored_by_text_projection() -> None:
    assert loads(r"{\rtf1 left\vendorword123  middle\? right}").text == (
        "left middle right"
    )


def test_non_text_destinations_and_fields_are_never_evaluated() -> None:
    document = loads(
        r"{\rtf1 before {\field{\*\fldinst INCLUDETEXT dangerous.txt}"
        r"{\fldrslt visible}} {\pict\pngblip external bytes} after}"
    )

    assert document.text == "before visible  after"
    assert {item.code for item in document.diagnostics} == {"destination-skipped"}
    assert "dangerous.txt" not in document.text
    assert "external bytes" not in document.text


def test_unknown_starred_destination_is_skipped_with_diagnostic() -> None:
    document = loads(r"{\rtf1 keep {\*\vendorcontrol do-not-show} visible}")

    assert document.text == "keep  visible"
    assert [item.code for item in document.diagnostics] == ["unsupported-destination"]


def test_binary_data_is_opaque_and_braces_do_not_change_grouping() -> None:
    document = loads(r"{\rtf1 A\bin3 {}}B}")

    assert document.text == "AB"
    assert any(
        isinstance(node, BinaryData) and node.value == "{}}"
        for node in document.root.children
    )
    assert not any(isinstance(node, Group) for node in document.root.children)


@pytest.mark.parametrize(
    ("source", "code"),
    [
        ("{\\rtf1 text", "unclosed-group"),
        ("{\\rtf1 text}}", "unexpected-close"),
        ("{\\rtf2 text}", "unsupported-version"),
        ("{\\rtf1 \\'xz}", "invalid-hex-escape"),
        ("{\\rtf1 trailing\\", "trailing-escape"),
        ("{\\rtf1 \\bin-1 x}", "invalid-binary-length"),
        ("{\\rtf1 \\bin4 abc", "truncated-binary-data"),
        ("not RTF", "content-outside-group"),
    ],
)
def test_malformed_or_unsupported_input_has_explicit_errors(
    source: str, code: str
) -> None:
    with pytest.raises(ParseError) as error:
        loads(source)

    assert error.value.code == code
    assert error.value.span.start_line >= 1
    assert error.value.span.start_column >= 1


def test_error_location_tracks_source_line_and_column() -> None:
    with pytest.raises(ParseError) as error:
        loads("{\\rtf1\r\n text\\'xz}")

    assert error.value.span.start_line == 2
    assert error.value.span.start_column == 6


def test_unicode_controls_require_valid_parameters() -> None:
    with pytest.raises(ParseError, match=r"\\u requires") as error:
        loads(r"{\rtf1 \u text}")
    assert error.value.code == "invalid-unicode-escape"

    with pytest.raises(ParseError, match=r"\\u requires") as error:
        loads(r"{\rtf1 \u65535?}")
    assert error.value.code == "invalid-unicode-escape"

    with pytest.raises(ParseError, match=r"\\uc requires") as error:
        loads(r"{\rtf1 \uc-1 text}")
    assert error.value.code == "invalid-unicode-fallback"


@pytest.mark.parametrize(
    ("limits", "source", "code"),
    [
        (Limits(max_input_chars=5), r"{\rtf1}", "input-limit-exceeded"),
        (Limits(max_nesting=1), r"{\rtf1 {x}}", "nesting-limit-exceeded"),
        (Limits(max_nodes=2), r"{\rtf1 x}", "node-limit-exceeded"),
    ],
)
def test_resource_limits_are_enforced(limits: Limits, source: str, code: str) -> None:
    with pytest.raises(ParseError) as error:
        loads(source, limits=limits)
    assert error.value.code == code


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_input_chars": 0},
        {"max_nesting": -1},
        {"max_nodes": True},
    ],
)
def test_limits_must_be_positive_integers(kwargs: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        Limits(**kwargs)


def test_unsupported_codepage_is_diagnostic_not_a_crash() -> None:
    document = loads(r"{\rtf1\ansicpg999999 \'e9}")

    assert document.text == "é"
    assert [item.code for item in document.diagnostics] == ["unsupported-codepage"]


def test_non_string_source_is_rejected() -> None:
    with pytest.raises(TypeError, match="source must be a str"):
        loads(b"{\\rtf1 text}")  # type: ignore[arg-type]
