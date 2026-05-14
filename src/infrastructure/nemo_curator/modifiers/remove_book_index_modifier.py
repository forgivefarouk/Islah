import re

from nemo_curator.stages.text.modifiers import DocumentModifier


class RemoveBookIndexModifier(DocumentModifier):
    """
    Generic remover for book index / table-of-contents fragments.

    It detects structural patterns like:

    7 Chapter Title 88
    7.1 Section Title . . . . . . . . . . . . . . . . 91
    7.1.1 Subsection Title . . . . . . . . . . . . . . 92

    It does NOT depend on specific book words like RLHF, DPO, etc.
    """

    def __init__(
        self,
        min_index_lines: int = 3,
        min_index_ratio: float = 0.45,
        remove_full_document: bool = True,
        remove_index_lines_from_mixed_text: bool = True,
    ) -> None:
        super().__init__()

        # Required by your installed NeMo Curator version
        self._name = "remove_book_index_modifier"

        self.min_index_lines = min_index_lines
        self.min_index_ratio = min_index_ratio
        self.remove_full_document = remove_full_document
        self.remove_index_lines_from_mixed_text = remove_index_lines_from_mixed_text

        self.heading_pattern = re.compile(
            r"^\s*(contents|table\s+of\s+contents|index)\s*$",
            flags=re.IGNORECASE,
        )

        # Generic TOC/index line:
        #
        # 7 Reasoning Training & Inference-Time Scaling 88
        # 7.1 The Origins of New Reasoning Models .... 91
        # 8.1.2 DPO Derivation . . . . . . . . . . . . 101
        # 9.1.1 1. Generating Completions .... 111
        #
        # Structure:
        #   start number: 7 / 7.1 / 7.1.1
        #   title: at least some text
        #   optional dot leaders
        #   ending page number
        self.index_line_pattern = re.compile(
            r"""
            ^\s*
            \d+(?:\.\d+)*          # 7 OR 7.1 OR 7.1.1
            \s+
            .{3,}?                 # title text
            (?:\s+(?:\.\s*){3,})?  # optional dot leaders: . . . . .
            \s+
            \d{1,5}                # page number
            \s*$
            """,
            flags=re.VERBOSE,
        )

        # Generic footer-like line:
        #
        # rlhfbook.com 3
        # some-book.org 12
        # Page 3
        # - 3 -
        #
        # This is optional cleanup after index lines are detected.
        self.footer_pattern = re.compile(
            r"""
            ^\s*
            (
                [\w.-]+\.[a-z]{2,10}\s+\d{1,5}
                |
                page\s+\d{1,5}
                |
                -\s*\d{1,5}\s*-
                |
                \d{1,5}
            )
            \s*$
            """,
            flags=re.IGNORECASE | re.VERBOSE,
        )

    def _is_heading_line(self, line: str) -> bool:
        return bool(self.heading_pattern.match(line))

    def _is_index_line(self, line: str) -> bool:
        return bool(self.index_line_pattern.match(line))

    def _is_footer_line(self, line: str) -> bool:
        return bool(self.footer_pattern.match(line))

    def _get_lines(self, text: str) -> list[str]:
        return [line.strip() for line in text.splitlines() if line.strip()]

    def _index_stats(self, text: str) -> tuple[int, int, float, bool]:
        lines = self._get_lines(text)

        if not lines:
            return 0, 0, 0.0, False

        index_lines = 0
        has_heading = False

        for line in lines:
            if self._is_heading_line(line):
                has_heading = True
                index_lines += 1
            elif self._is_index_line(line):
                index_lines += 1

        ratio = index_lines / len(lines)

        return index_lines, len(lines), ratio, has_heading

    def _looks_like_index_block(self, text: str) -> bool:
        index_lines, total_lines, ratio, has_heading = self._index_stats(text)

        if total_lines == 0:
            return False

        # Strong signal: explicit Contents / Index heading
        if has_heading and index_lines >= 2:
            return True

        # Generic signal: many numbered-title-page lines
        if index_lines >= self.min_index_lines and ratio >= self.min_index_ratio:
            return True

        return False

    def _remove_index_lines(self, text: str) -> str:
        cleaned_lines = []

        for line in text.splitlines():
            stripped = line.strip()

            if not stripped:
                cleaned_lines.append(line)
                continue

            if self._is_heading_line(stripped):
                continue

            if self._is_index_line(stripped):
                continue

            # Remove generic footer/page number lines.
            # This is useful when the whole block is an index fragment.
            if self._is_footer_line(stripped):
                continue

            cleaned_lines.append(line)

        return "\n".join(cleaned_lines).strip()

    def modify_document(self, text: str) -> str:
        if not isinstance(text, str):
            return text

        # Case 1:
        # The whole document/page looks like an index/table of contents.
        if self._looks_like_index_block(text):
            if self.remove_full_document:
                return ""

            return self._remove_index_lines(text)

        # Case 2:
        # Mixed text where some index-like lines leaked into real content.
        if self.remove_index_lines_from_mixed_text:
            return self._remove_index_lines(text)

        return text