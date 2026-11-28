"""Build the ERPNext English->Arabic term glossary from the official Arabic UI translations (Frappe + ERPNext .po files)."""
import json, re, sys

def read_po(path):
	out, mid, mstr, cur = {}, None, None, None
	for line in open(path, encoding="utf-8"):
		line = line.rstrip("\n")
		if line.startswith("msgid "): 
			if mid and mstr: out[mid] = mstr
			mid, mstr, cur = json.loads(line[6:]), "", "id"
		elif line.startswith("msgstr "): mstr, cur = json.loads(line[7:]), "str"
		elif line.startswith('"') and cur == "id": mid += json.loads(line)
		elif line.startswith('"') and cur == "str": mstr += json.loads(line)
		elif not line.strip():
			if mid and mstr: out[mid] = mstr
			mid, mstr, cur = None, None, None
	if mid and mstr: out[mid] = mstr
	return out

pos = sys.argv[1:-1]; dst = sys.argv[-1]
gl = {}
for p in pos:
	for k, v in read_po(p).items():
		k = k.strip(); v = v.strip()
		if not k or not v or "{" in k or "%" in k or "\n" in k or len(k.split()) > 4 or len(k) < 3: continue
		if not re.match(r"^[A-Za-z][A-Za-z0-9 &/'\-]+$", k): continue
		if not re.search("[\u0600-\u06ff]", v): continue
		if k[0].islower() and len(k.split()) == 1: continue  # plain lowercase words are too ambiguous
		gl.setdefault(k, v)
json.dump(gl, open(dst, "w", encoding="utf-8"), ensure_ascii=False, sort_keys=True)
print(len(gl), "terms")
