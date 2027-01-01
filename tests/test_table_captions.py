"""Tables of the text carry a caption, so they are numbered and listed (check step ``tables``)."""

from __future__ import annotations

import unittest

from handbookforge.table_captions import uncaptioned_tables

TABLE = "| A | B |\n| :--- | :--- |\n| 1 | 2 |\n"


class UncaptionedTablesTests(unittest.TestCase):
    def test_a_table_with_a_caption_passes(self):
        self.assertEqual(uncaptioned_tables("Intro.\n\n" + TABLE + "\n: Two columns\n"), [])

    def test_table_colon_caption_passes(self):
        self.assertEqual(uncaptioned_tables(TABLE + "\nTable: Two columns\n"), [])

    def test_a_table_without_a_caption_is_reported_at_its_first_line(self):
        self.assertEqual(uncaptioned_tables("Intro.\n\n" + TABLE + "\nNext paragraph.\n"), [3])

    def test_a_table_at_the_end_of_the_file_is_reported(self):
        self.assertEqual(uncaptioned_tables(TABLE), [1])

    def test_tables_in_callouts_are_not_numbered_and_not_reported(self):
        text = '::: {.callout-important title="Decision & Trade-off"}\nChoose.\n\n' + TABLE + ":::\n"
        self.assertEqual(uncaptioned_tables(text), [])

    def test_a_table_after_a_closed_callout_is_reported(self):
        text = "::: {.callout-note}\nNote.\n:::\n\n" + TABLE
        self.assertEqual(uncaptioned_tables(text), [5])

    def test_a_table_in_another_div_is_reported(self):
        self.assertEqual(uncaptioned_tables("::: {.column-page}\n" + TABLE + ":::\n"), [2])

    def test_tables_in_code_fences_are_ignored(self):
        self.assertEqual(uncaptioned_tables("```markdown\n" + TABLE + "```\n"), [])

    def test_a_pipe_line_without_a_separator_is_not_a_table(self):
        self.assertEqual(uncaptioned_tables("| not a table |\n\nText.\n"), [])


if __name__ == "__main__":
    unittest.main()
