"""Build the bundled docs index from the official ERPNext user manual (MIT licence).
Usage: python scripts/build_docs_index.py /path/to/erpnext_documentation/erpnext_documentation/www/docs/v13/user/manual/en
Offline, no external service. Output: orbit_desk/docs_index/en.json"""
import json, os, re, sys

SRC = sys.argv[1]
OUT = os.path.join(os.path.dirname(__file__), "..", "orbit_desk", "docs_index", "en.json")
MODULE = {"CRM": "CRM", "accounts": "Accounts", "agriculture": "Agriculture", "asset": "Assets", "automation": "Automation",
	"buying": "Buying", "customer-portal": "Customer Portal", "customize-erpnext": "Customization", "education": "Education",
	"erpnext_integration": "Integrations", "healthcare": "Healthcare", "hospitality": "Hospitality", "human-resources": "HR",
	"loan-management": "Loans", "manufacturing": "Manufacturing", "non_profit": "Non Profit", "projects": "Projects",
	"quality-management": "Quality", "regional": "Regional", "selling": "Selling", "setting-up": "Setup", "stock": "Stock",
	"support": "Support", "using-erpnext": "Using ERPNext", "website": "Website", "introduction": "Introduction"}

def clean(t):
	t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
	t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)
	t = re.sub(r"<[^>]+>", " ", t)
	t = re.sub(r"\{next\}|\{index\}", "", t)
	return re.sub(r"[ \t]+", " ", t).strip()

passages = []
for root, _, files in os.walk(SRC):
	for f in sorted(files):
		if not f.endswith(".md") or f in ("contents.md", "translations.md"):
			continue
		p = os.path.join(root, f); rel = os.path.relpath(p, SRC)
		mod = MODULE.get(rel.split(os.sep)[0], rel.split(os.sep)[0])
		raw = open(p, encoding="utf-8", errors="ignore").read()
		m = re.match(r"\s*#\s+(.+)", raw); title = clean(m.group(1)) if m else f[:-3].replace("-", " ").title()
		url = "https://docs.erpnext.com/docs/v13/user/manual/en/" + rel[:-3].replace(os.sep, "/")
		head = title
		for block in re.split(r"\n(?=#{2,3} )", raw):
			hm = re.match(r"#{2,3}\s+(.+)", block)
			if hm: head = title + " > " + clean(hm.group(1))
			body = clean(re.sub(r"^#+ .*\n", "", block, count=1)) if not block.lstrip().startswith("# ") else clean(re.sub(r"^\s*# .*\n", "", block, count=1))
			body = re.sub(r"\n{2,}", "\n", body)
			while len(body) > 1100:
				cut = body.rfind("\n", 0, 1100); cut = cut if cut > 400 else 1100
				passages.append({"m": mod, "t": head, "u": url, "x": body[:cut].strip()}); body = body[cut:].strip()
			if len(body) > 60:
				passages.append({"m": mod, "t": head, "u": url, "x": body})
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(passages, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
mods = {}
for p in passages: mods[p["m"]] = mods.get(p["m"], 0) + 1
print(len(passages), "passages", os.path.getsize(OUT) // 1024, "KB"); print(mods)
