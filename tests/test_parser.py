from __future__ import annotations

from pathlib import Path

import unittest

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


class ParserTests(unittest.TestCase):
    def test_loads_preserves_source_structure_and_locations(self) -> None:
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

    def test_parse_is_an_alias_for_loads(self) -> None:
        assert parse(r"{\rtf1 text}").text == "text"

    def test_escaped_characters_and_hex_bytes_use_declared_codepage(self) -> None:
        document = loads(r"{\rtf1\ansi\ansicpg1252 Caf\'e9 \{safe\}\\}")

        assert document.text == "Café {safe}\\"
        assert any(isinstance(node, HexByte) for node in document.root.children)

    def test_codepage_fixture(self) -> None:
        source = (FIXTURES / "codepage.rtf").read_text(encoding="ascii")

        assert loads(source).text == "Café"

    def test_unicode_fallback_and_surrogate_pairs(self) -> None:
        document = loads(r"{\rtf1\uc1 A \u233? \u-10179?\u-8704?}")

        assert document.text == "A é 😀"

    def test_unicode_fallback_setting_is_group_scoped(self) -> None:
        document = loads(r"{\rtf1\uc1 A{\uc0\u233}?\u233?}")

        assert document.text == "Aé?é"

    def test_unicode_fallback_counts_multibyte_codepage_characters(self) -> None:
        document = loads(r"{\rtf1\ansi\ansicpg932\uc1\u12354\'82\'a0Z}")

        assert document.text == "あZ"

    def test_control_words_create_common_text_structure(self) -> None:
        assert loads(r"{\rtf1 first\par second\line third\tab end}").text == (
            "first\nsecond\nthird\tend"
        )

    def test_unknown_controls_are_ignored_by_text_projection(self) -> None:
        assert loads(r"{\rtf1 left\vendorword123  middle\? right}").text == (
            "left middle right"
        )

    def test_non_text_destinations_and_fields_are_never_evaluated(self) -> None:
        document = loads(
            r"{\rtf1 before {\field{\*\fldinst INCLUDETEXT dangerous.txt}"
            r"{\fldrslt visible}} {\pict\pngblip external bytes} after}"
        )

        assert document.text == "before visible  after"
        assert {item.code for item in document.diagnostics} == {"destination-skipped"}
        assert "dangerous.txt" not in document.text
        assert "external bytes" not in document.text

    def test_unknown_starred_destination_is_skipped_with_diagnostic(self) -> None:
        document = loads(r"{\rtf1 keep {\*\vendorcontrol do-not-show} visible}")

        assert document.text == "keep  visible"
        assert [item.code for item in document.diagnostics] == ["unsupported-destination"]

    def test_binary_data_is_opaque_and_braces_do_not_change_grouping(self) -> None:
        document = loads(r"{\rtf1 A\bin3 {}}B}")

        assert document.text == "AB"
        assert any(
            isinstance(node, BinaryData) and node.value == "{}}"
            for node in document.root.children
        )
        assert not any(isinstance(node, Group) for node in document.root.children)

    def test_malformed_or_unsupported_input_has_explicit_errors(self) -> None:
        for source, code in [('{\\rtf1 text', 'unclosed-group'), ('{\\rtf1 text}}', 'unexpected-close'), ('{\\rtf2 text}', 'unsupported-version'), ("{\\rtf1 \\'xz}", 'invalid-hex-escape'), ('{\\rtf1 trailing\\', 'trailing-escape'), ('{\\rtf1 \\bin-1 x}', 'invalid-binary-length'), ('{\\rtf1 \\bin4 abc', 'truncated-binary-data'), ('not RTF', 'content-outside-group')]:
            with self.subTest(source=source, code=code):
                with self.assertRaises(ParseError) as error:
                    loads(source)

                assert error.exception.code == code
                assert error.exception.span.start_line >= 1
                assert error.exception.span.start_column >= 1

    def test_error_location_tracks_source_line_and_column(self) -> None:
        with self.assertRaises(ParseError) as error:
            loads("{\\rtf1\r\n text\\'xz}")

        assert error.exception.span.start_line == 2
        assert error.exception.span.start_column == 6

    def test_unicode_controls_require_valid_parameters(self) -> None:
        with self.assertRaisesRegex(ParseError, r"\\u requires") as error:
            loads(r"{\rtf1 \u text}")
        assert error.exception.code == "invalid-unicode-escape"

        with self.assertRaisesRegex(ParseError, r"\\u requires") as error:
            loads(r"{\rtf1 \u65535?}")
        assert error.exception.code == "invalid-unicode-escape"

        with self.assertRaisesRegex(ParseError, r"\\uc requires") as error:
            loads(r"{\rtf1 \uc-1 text}")
        assert error.exception.code == "invalid-unicode-fallback"

    def test_resource_limits_are_enforced(self) -> None:
        for limits, source, code in [(Limits(max_input_chars=5), '{\\rtf1}', 'input-limit-exceeded'), (Limits(max_nesting=1), '{\\rtf1 {x}}', 'nesting-limit-exceeded'), (Limits(max_nodes=2), '{\\rtf1 x}', 'node-limit-exceeded')]:
            with self.subTest(limits=limits, source=source, code=code):
                with self.assertRaises(ParseError) as error:
                    loads(source, limits=limits)
                assert error.exception.code == code

    def test_limits_must_be_positive_integers(self) -> None:
        for kwargs in [{'max_input_chars': 0}, {'max_nesting': -1}, {'max_nodes': True}]:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    Limits(**kwargs)

    def test_unsupported_codepage_is_diagnostic_not_a_crash(self) -> None:
        document = loads(r"{\rtf1\ansicpg999999 \'e9}")

        assert document.text == "é"
        assert [item.code for item in document.diagnostics] == ["unsupported-codepage"]

    def test_non_string_source_is_rejected(self) -> None:
        with self.assertRaisesRegex(TypeError, "source must be a str"):
            loads(b"{\\rtf1 text}")  # type: ignore[arg-type]
