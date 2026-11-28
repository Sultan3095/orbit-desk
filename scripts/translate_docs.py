"""Machine-translate the bundled ERPNext manual index to Arabic with MADLAD-400 3B (Apache-2.0, CTranslate2 int8, runs on CPU, free).
ERPNext menu paths and multi-word terms are forced to the wording of ERPNext's own Arabic UI (glossary_ar.json).
Usage: translate_docs.py SHARD NSHARDS OUT.json MODEL_DIR [LIMIT]"""
import json, re, sys, time, os
import ctranslate2, sentencepiece as spm

HERE = os.path.dirname(os.path.abspath(__file__)); IDX = os.path.join(HERE, "..", "orbit_desk", "docs_index")
shard, nshards, out_path, model_dir = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
limit = int(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[5] not in ("", "0", "null") else None

docs = json.load(open(os.path.join(IDX, "en.json"), encoding="utf-8"))
G = json.load(open(os.path.join(IDX, "glossary_ar.json"), encoding="utf-8"))
sp = spm.SentencePieceProcessor(os.path.join(model_dir, "spiece.model"))
tr = ctranslate2.Translator(model_dir, device="cpu", compute_type="int8", inter_threads=1, intra_threads=os.cpu_count() or 4)
T0 = time.time()

def mt_batch(texts):
	"""Translate unique strings, longest first in batches. Returns dict."""
	uniq = sorted(set(texts), key=len, reverse=True); res = {}
	for i in range(0, len(uniq), 64):
		chunk = uniq[i:i + 64]
		toks = [sp.encode("<2ar> " + t, out_type=str) for t in chunk]
		cap = min(420, int(1.7 * max(len(x) for x in toks)) + 12)  # MADLAD can loop and paraphrase twice; cap output by input length
		outs = tr.translate_batch(toks, beam_size=2, max_decoding_length=cap, repetition_penalty=1.15, no_repeat_ngram_size=4, batch_type="tokens", max_batch_size=1536)
		for t, o in zip(chunk, outs): res[t] = sp.decode(o.hypotheses[0])
		if (i // 64) % 10 == 0: print(f"  mt {i}/{len(uniq)} {time.time()-T0:.0f}s", flush=True)
	return res

import difflib
ERP_BAD = re.compile(r"(?:نظام\s+)?(?:تخطيط\s+موارد\s+المؤسسة|تخطيط\s+موارد\s+المؤسسات)\s+(?:التالي|Next|القادم|التالية)|ERPNext\s*التالي|إي?\s*آر\s*بي\s*نكست|ERP\s*Next")
def dedupe(s):
	"""Drop a sentence that repeats (nearly) the one before it, a known MADLAD habit."""
	parts = re.split(r"(?<=[.!?؟])\s*", s); keep = []
	for p in parts:
		if not p.strip(): continue
		if keep and difflib.SequenceMatcher(None, keep[-1], p).ratio() > 0.6: continue
		keep.append(p)
	return " ".join(keep)
def clean(s):
	return dedupe(ERP_BAD.sub("ERPNext", s))

def gl_term(s):
	s = s.strip(); return G.get(s) or G.get(s.title())

LEAD = re.compile(r"^(\s*(?:#{1,6}|[-*+]|\d+\.|>)\s+)")
SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z*`\[(])")
def plan_line(line):
	"""-> ('keep', text) | ('path', text) | ('mt', lead, [segments])"""
	if not re.search("[A-Za-z]{3}", line): return ("keep", line)
	if line.startswith("    ") or line.startswith("\t") or line.strip().startswith("```"): return ("keep", line)
	st = line.lstrip()
	if st.startswith(">") and st[1:].count(">") >= 1:
		parts = [x.strip() for x in re.split(r"\s*>\s*", st.lstrip("> ").strip()) if x.strip()]
		return ("path", "> " + " > ".join(gl_term(x) or x for x in parts))
	m = LEAD.match(line); lead = m.group(1) if m else ""; core = line[len(lead):]
	segs = SENT.split(core) if len(core) > 300 else [core]
	return ("mt", lead, [s for s in segs if s.strip()])

mine = [(i, d) for i, d in enumerate(docs) if i % nshards == shard][:limit]
plans = {}; texts = []
for i, d in mine:
	pl = [plan_line(l) for l in d["x"].split("\n")]; plans[i] = pl
	for p in pl:
		if p[0] == "mt": texts += [s for s in p[2] if re.search("[A-Za-z]{3}", s)]
	for seg in d["t"].split(" > "):
		if not gl_term(seg): texts.append(seg.strip())

# term fix-up map: MT's own rendering of a multi-word ERPNext term -> the official ERPNext Arabic wording
alltext = "\n".join(d["x"] for _, d in mine)
cand = [t for t in G if len(t.split()) >= 2 and len(re.findall(re.escape(t), alltext)) >= 2]
cand = sorted(cand, key=lambda t: -len(re.findall(re.escape(t), alltext)))[:1200]
print("shard", shard, "docs", len(mine), "segments", len(set(texts)), "terms", len(cand), flush=True)
mt = mt_batch(texts + cand)
fix = {mt[t].strip(): G[t] for t in cand if mt[t].strip() and mt[t].strip() != G[t] and len(mt[t].strip()) >= 6}
fixes = sorted(fix, key=len, reverse=True)
FIX_RE = re.compile("(?<![\u0600-\u06ff])(" + "|".join(re.escape(f) for f in fixes) + ")(?![\u0600-\u06ff])") if fixes else None
nfix = [0]
def fixup(s):
	if not FIX_RE: return s
	def r(m): nfix[0] += 1; return fix[m.group(1)]
	return FIX_RE.sub(r, s)

out = {}; stats = {"lines": 0, "mt": 0, "path": 0, "keep": 0}
for i, d in mine:
	lines = []
	for p in plans[i]:
		stats["lines"] += 1; stats[p[0]] += 1
		if p[0] in ("keep", "path"): lines.append(p[1])
		else: lines.append(p[1] + fixup(clean(" ".join(mt.get(s, s) for s in p[2]))))
	title = " > ".join(gl_term(s) or fixup(mt.get(s.strip(), s)) for s in d["t"].split(" > "))
	out[str(i)] = {"t": title, "x": "\n".join(lines)}
stats["term_fixes"] = nfix[0]; stats["fix_terms"] = len(fix); stats["seconds"] = round(time.time() - T0)
json.dump({"shard": shard, "n": len(out), "stats": stats, "docs": out}, open(out_path, "w", encoding="utf-8"), ensure_ascii=False)
print("DONE", shard, len(out), stats)
