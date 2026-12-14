# Copyright (c) 2026 Abdulrahman Aloqayli
# SPDX-License-Identifier: MIT

import unittest

from dtk_finance.text import plain_text


class TestPlainText(unittest.TestCase):
	def test_text_editor_html(self):
		value = '<div class="ql-editor read-mode"><p>Taxi airport</p><p>to office &amp; back</p></div>'
		self.assertEqual(plain_text(value), "Taxi airport to office & back")

	def test_plain_text_unchanged(self):
		self.assertEqual(plain_text("Fuel_card *2*"), "Fuel_card *2*")

	def test_empty(self):
		self.assertEqual(plain_text(None), "")
		self.assertEqual(plain_text(""), "")
		self.assertEqual(plain_text("<p><br></p>"), "")

	def test_inline_tags_join(self):
		self.assertEqual(plain_text("Tax<b>i</b> fare"), "Taxi fare")

	def test_line_breaks_and_lists(self):
		self.assertEqual(plain_text("Hotel<br>2 nights<ul><li>Riyadh</li><li>Jeddah</li></ul>"), "Hotel 2 nights Riyadh Jeddah")

	def test_entities(self):
		self.assertEqual(plain_text("Driver&#8217;s lunch&nbsp;&#x26; tip &lt;20&gt;"), "Driver’s lunch & tip <20>")

	def test_comments_removed(self):
		self.assertEqual(plain_text("<!-- note -->Parking"), "Parking")


if __name__ == "__main__":
	unittest.main()
