import json
import os
import re
import unittest

DOCS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "docs_index")


def load(name):
	with open(os.path.join(DOCS_DIR, name), encoding="utf-8") as f:
		return json.load(f)


def latin(s):
	return len(re.sub(r"[^A-Za-z]", "", s))


def arab(s):
	return len(re.sub(r"[^؀-ۿ]", "", s))


# Lines that legitimately stay Latin even though they differ from the English
# original: brand names, file paths, URLs, code in backticks, example data.
KEEP_PATTERNS = [
	r"`", r"https?://", r"\.erpnext\.", r"/api/", r"/Apps/", r"github",
	r"QuickBooks", r"Razor[Pp]ay", r"Packlink", r"Sendcloud", r"LetMeShip",
	r"Shopify", r"WooCommerce", r"Braintree", r"Datev", r"DATEV",
	r"Google", r"Card Validator", r"MS Excel", r"Open Office",
	r"Active Directory", r"LDAP", r"CSV", r"JSON", r"E Way Bill",
	r"Daucus Carota", r"Utah Automation", r"Arcu Vel Quam",
	r"\[host-name\]",
]
KEEP_RE = re.compile("|".join(KEEP_PATTERNS), re.IGNORECASE)


class TestArabicDocsIndex(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.en = load("en.json")
		cls.ar = load("ar.json")
		cls.glossary = load("glossary_ar.json")

	def test_same_doc_count(self):
		self.assertEqual(len(self.en), len(self.ar))
		self.assertEqual({str(i) for i in range(len(self.en))}, set(self.ar))

	def test_line_counts_aligned(self):
		bad = []
		for i, doc in enumerate(self.en):
			a = self.ar[str(i)]
			if len(doc["x"].split("\n")) != len(a["x"].split("\n")):
				bad.append(i)
		self.assertEqual([], bad)

	def test_no_machine_translation_garbage(self):
		# An Arabic line must not be mostly Latin unless it matches its
		# English original exactly or is an allowed brand/code line.
		bad = []
		for i, doc in enumerate(self.en):
			a = self.ar[str(i)]
			en_lines = doc["x"].split("\n")
			for n, line in enumerate(a["x"].split("\n")):
				s = line.strip()
				if not s:
					continue
				if latin(s) >= 8 and latin(s) > arab(s):
					if n < len(en_lines) and s == en_lines[n].strip():
						continue
					if KEEP_RE.search(s):
						continue
					bad.append((i, n, s[:60]))
		self.assertEqual([], bad)

	def test_terminology_matches_glossary(self):
		# "Lead" is عميل محتمل (user's choice, overriding the official
		# glossary's مبادرة البيع); never the older MT choices.
		for i, a in self.ar.items():
			for banned in ("فرصة تجارية", "مبادرة البيع", "الرصاص"):
				self.assertNotIn(banned, a["x"], msg=f"doc {i}")
				self.assertNotIn(banned, a["t"], msg=f"doc {i}")

	def test_titles_have_no_underscores_in_arabic(self):
		bad = [k for k, a in self.ar.items() if re.search(r"[؀-ۿ]_", a["t"])]
		self.assertEqual([], bad)

	def test_front_matter_keys_not_translated(self):
		# Metadata keys such as keywords: must stay English on both sides.
		en_kw = sum(
			1
			for d in self.en
			for line in d["x"].split("\n")
			if line.startswith("keywords:")
		)
		ar_kw = sum(
			1
			for a in self.ar.values()
			for line in a["x"].split("\n")
			if line.startswith("keywords:")
		)
		self.assertEqual(en_kw, ar_kw)
