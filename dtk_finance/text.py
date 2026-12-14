# Copyright (c) 2026 Abdulrahman Aloqayli
# SPDX-License-Identifier: MIT

"""Plain text from Text Editor HTML. No Frappe imports, so it is unit-tested in plain Python."""

import html
import re

# Block-level tags, opening or closing, separate words; inline tags (b, i, span, a) do not.
BLOCK_TAG = re.compile(
	r"</?(?:p|div|br|li|ul|ol|h[1-6]|table|thead|tbody|tr|td|th|blockquote|pre|hr)\b[^>]*>", re.I
)
TAG = re.compile(r"(<!--.*?-->|<[^>]*>)", re.S)  # as frappe.utils.strip_html


def plain_text(value: str | None) -> str:
	"""The text of a Text Editor value (the desk saves Description as HTML), on one line.

	Blocks and line breaks become spaces, tags and comments go, entities are decoded, and runs of
	whitespace (non-breaking spaces included) become one space.
	"""
	text = BLOCK_TAG.sub(" ", value or "")
	text = html.unescape(TAG.sub("", text))
	return " ".join(text.split())
