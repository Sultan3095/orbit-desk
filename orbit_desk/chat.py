"""Docs chatbot backend. Local search only (BM25 over the bundled official ERPNext manual,
plus labels of the installed DocTypes). No external API, nothing leaves the server."""
import json, math, os, re

import frappe

_IDX = {}
_AR_DIAC = re.compile("[\u064b-\u065f\u0670\u0640]")
_STOP = set("a an the of to in on for and or is are be how do does i can my me what which with from by it this that as at if when where why you your we our".split())
# Arabic (normalised) -> English doc terms, so an Arabic question can find English docs.
AR = {
	"فاتوره": "invoice", "فواتير": "invoice", "مبيعات": "sales selling", "بيع": "selling sales", "عميل": "customer", "عملاء": "customer",
	"مورد": "supplier", "موردين": "supplier", "شراء": "purchase buying", "مشتريات": "purchase buying", "مخزن": "stock warehouse",
	"مخزون": "stock inventory", "صنف": "item", "اصناف": "item", "منتج": "item product", "موظف": "employee", "موظفين": "employee",
	"اجازه": "leave", "اجازات": "leave", "راتب": "salary payroll", "رواتب": "salary payroll", "مرتب": "salary payroll", "مرتبات": "salary payroll", "حضور": "attendance", "انصراف": "attendance",
	"حسابات": "accounts accounting", "محاسبه": "accounting accounts", "قيد": "journal entry", "يوميه": "journal", "دفع": "payment",
	"سداد": "payment", "مدفوعات": "payment", "ضريبه": "tax", "ضرائب": "tax", "شركه": "company", "عرض": "quotation", "اسعار": "price quotation",
	"سعر": "price", "طلب": "order", "امر": "order", "توريد": "delivery supply", "تسليم": "delivery", "تصنيع": "manufacturing production",
	"انتاج": "production manufacturing", "مشروع": "project", "مشاريع": "project", "مهمه": "task", "مهام": "task", "اصول": "asset",
	"اصل": "asset", "اهلاك": "depreciation", "ميزانيه": "budget", "تكلفه": "cost", "مركز": "center", "عميل محتمل": "lead", "فرصه": "opportunity",
	"تذكره": "issue ticket", "دعم": "support", "جوده": "quality", "تقرير": "report", "تقارير": "report", "صلاحيات": "permission role",
	"صلاحيه": "permission", "مستخدم": "user", "مستخدمين": "user", "اعداد": "setup settings", "اعدادات": "settings setup",
	"تخصيص": "customize customization", "حقل": "field", "نموذج": "form doctype", "طباعه": "print", "بريد": "email", "ايميل": "email",
	"مستودع": "warehouse", "جرد": "stock reconciliation", "دفعه": "batch", "رقم تسلسلي": "serial", "تسلسلي": "serial", "عمله": "currency",
	"سنه ماليه": "fiscal year", "بنك": "bank", "تسويه": "reconciliation", "خصم": "discount", "عموله": "commission", "مرتجع": "return",
	"اشعار": "note credit debit", "تعيين": "appointment hiring", "توظيف": "recruitment job", "تقييم": "appraisal evaluation",
	"مصروفات": "expense", "مصروف": "expense", "سلفه": "advance loan", "قرض": "loan", "اشتراك": "subscription", "موقع": "website",
	"ويب": "website", "تكامل": "integration", "نسخ احتياطي": "backup", "استيراد": "import data", "تصدير": "export", "حذف": "delete cancel",
	"الغاء": "cancel", "تعديل": "amend edit", "اعتماد": "approval submit", "سير عمل": "workflow", "اشعارات": "notification",
}
_AR_STOP = set(norm for norm in "كيف ازاي اعمل اضيف اضافه جديد جديده ما ماذا هل في من علي الي عن لو اريد عايز انشاء انشئ اعمل يمكن ممكن لي لا هو هي هذا هذه كل بعد قبل مع ان او و".split())
_AR_KEYS = sorted(AR, key=len, reverse=True)


def norm_ar(t):
	t = _AR_DIAC.sub("", t or "")
	t = re.sub("[\u0623\u0625\u0622]", "\u0627", t).replace("\u0649", "\u064a").replace("\u0629", "\u0647").replace("\u0624", "\u0648").replace("\u0626", "\u064a")
	t = re.sub("(?<=\\s)\u0627\u0644|^\u0627\u0644", "", t)  # drop the article
	return t


def is_arabic(t):
	return bool(re.search("[\u0600-\u06ff]", t or ""))


def tokens(text):
	text = norm_ar((text or "").lower())
	out = []
	for w in re.findall("[a-z0-9]+|[\u0600-\u06ff]+", text):
		if w in _STOP:
			continue
		if re.match("[a-z0-9]", w):
			if len(w) > 3 and w.endswith("ies"): w = w[:-3] + "y"
			elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"): w = w[:-1]
		out.append(w)
	return out


def expand_ar(q):
	n = norm_ar(q)
	extra = [AR[k] for k in _AR_KEYS if len(k) >= 3 and k in n]
	if re.search("اعمل|انشاء|انشئ|اضيف|اضافه|كيف اسجل|ازاي", n): extra.append("create new how")
	return " ".join(extra)


def ar_coverage(q):
	"""Share of Arabic content words that map to a doc term. Low share = off-topic question."""
	n = norm_ar(q); words = [w for w in re.findall("[\u0600-\u06ff]+", n) if w not in _AR_STOP and len(w) > 1]
	if not words: return 1.0
	mapped = sum(1 for w in words if any(len(k) >= 3 and k in w for k in AR))
	return mapped / len(words)


def _brain_rows():
	"""Custom Q&A and small-talk replies the user teaches the assistant. Preferred over the documentation."""
	if not (frappe.db.exists("DocType", "Orbit Chat QA") and frappe.db.exists("DocType", "Orbit Chat Reply")):
		return [], []
	try:
		qas = frappe.get_all("Orbit Chat QA", filters={"disabled": 0}, fields=["question", "answer"])
		replies = frappe.get_all("Orbit Chat Reply", filters={"disabled": 0}, fields=["trigger", "response"])
	except Exception:
		return [], []
	return qas, replies


def _q_words(t):
	return set(w for w in tokens(t) if w not in _AR_STOP and len(w) > 1)


def _brain_answer(question):
	"""A custom reply when the question matches what the user taught, else None."""
	nq = norm_ar((question or "").lower()).strip()
	qw = _q_words(question)
	if not nq:
		return None
	qas, replies = _brain_rows()
	for r in replies:
		trig = norm_ar((r.trigger or "").lower()).strip()
		if not trig:
			continue
		if nq == trig or (_q_words(r.trigger) and _q_words(r.trigger) == qw):
			return r.response
		# greeting followed by a short extra ("صباح الخير يا فندم") still greets
		if nq.startswith(trig) and 0 < len(nq) - len(trig) <= 25:
			return r.response
	best, best_score = None, 0.0
	for qa in qas:
		stored = _q_words(qa.question)
		if not stored:
			continue
		sn = norm_ar((qa.question or "").lower()).strip()
		if sn and (sn in nq or nq in sn):
			return qa.answer
		score = len(stored & qw) / len(stored)
		if score > best_score:
			best, best_score = qa, score
	if best:
		stored = _q_words(best.question)
		common = len(stored & qw)
		if (len(stored) >= 2 and best_score >= 0.6 and common >= 2) or qw == stored:
			return best.answer
	return None


def _load():
	if "docs" in _IDX:
		return _IDX
	p = os.path.join(os.path.dirname(__file__), "docs_index", "en.json")
	docs = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []
	for n, d in enumerate(docs): d["i"] = n
	ap = os.path.join(os.path.dirname(__file__), "docs_index", "ar.json")
	_IDX["ar"] = json.load(open(ap, encoding="utf-8")) if os.path.exists(ap) else {}
	df, lens, toks = {}, [], []
	for d in docs:
		tk = tokens(d["t"] + " " + d["t"] + " " + d["m"] + " " + d["x"])
		toks.append(tk); lens.append(len(tk))
		for w in set(tk): df[w] = df.get(w, 0) + 1
	tf = []
	for tk in toks:
		c = {}
		for w in tk: c[w] = c.get(w, 0) + 1
		tf.append(c)
	_IDX.update(docs=docs, df=df, lens=lens, tf=tf, avg=(sum(lens) / len(lens)) if lens else 1)
	return _IDX


def search(question, limit=3):
	ix = _load(); n = len(ix["docs"])
	if not n:
		return []
	qt = tokens(question + " " + (expand_ar(question) if is_arabic(question) else ""))
	qt = [w for w in qt if re.match("[a-z0-9]", w)]  # docs are English; unmatched Arabic words carry no signal
	if not qt:
		return []
	if is_arabic(question) and ar_coverage(question) < 0.5:
		return []
	k1, b = 1.4, 0.75; res = []
	for i, c in enumerate(ix["tf"]):
		s = 0.0
		for w in set(qt):
			f = c.get(w)
			if not f: continue
			idf = math.log(1 + (n - ix["df"][w] + .5) / (ix["df"][w] + .5))
			s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * ix["lens"][i] / ix["avg"]))
		if s:
			tt = set(tokens(ix["docs"][i]["t"].split(" > ")[0]))
			if tt and tt <= set(qt): s *= 1.8  # question names the doc page
			res.append((s, i))
	res.sort(reverse=True)
	# a hit counts only when enough distinct question words match the passage
	need = 1 if len(set(qt)) == 1 else 2
	out = []
	for s, i in res[:limit * 3]:
		hits = sum(1 for w in set(qt) if w in ix["tf"][i])
		if hits >= need and s >= 3.0:
			out.append((s, ix["docs"][i]))
		if len(out) >= limit: break
	return out


_YT_TS = re.compile(r"^\s*\d{1,2}:\d{2}(:\d{2})?[.,]\d{3}\s*-->\s*\d{1,2}:\d{2}(:\d{2})?[.,]\d{3}.*$")


def parse_captions(text):
	"""Plain text out of .srt/.vtt captions: drop counters, timecodes and tags, dedupe repeats."""
	out = []
	for line in (text or "").splitlines():
		s = line.strip()
		if not s or s.upper().startswith("WEBVTT") or s.isdigit() or _YT_TS.match(s):
			continue
		s = re.sub(r"<[^>]+>", "", s).strip()
		if s and (not out or out[-1] != s):
			out.append(s)
	return "\n".join(out)


def video_id(url):
	m = re.search(r"(?:youtube\.com/(?:watch\?[^#]*v=|shorts/|embed/)|youtu\.be/)([\w-]{11})", url or "")
	return m.group(1) if m else None


def _video_answer(question):
	"""Answer from a stored video transcript when it matches better than nothing."""
	if not frappe.db.exists("DocType", "Orbit Chat Video"):
		return None
	try:
		vids = frappe.get_all("Orbit Chat Video", filters={"disabled": 0}, fields=["title", "video_url", "transcript"])
	except Exception:
		return None
	qw = _q_words(question) | set(tokens(expand_ar(question)))
	qw.discard("")
	if not qw:
		return None
	best = None
	for v in vids:
		if not (v.transcript or "").strip():
			continue
		lines = v.transcript.split("\n")
		# each line's words plus their Arabic->English expansions, so an Arabic
		# question can match an English transcript and vice versa
		line_words = [_q_words(ln) | set(tokens(expand_ar(ln))) for ln in lines]
		tot = qw & set().union(*line_words) if line_words else set()
		ratio = len(tot) / len(qw)
		if len(tot) < 2 or ratio < 0.4:
			continue
		common, n = max((len(qw & lw), n) for n, lw in enumerate(line_words))
		score = len(tot) + ratio
		if not best or score > best[0]:
			best = (score, v, "\n".join(lines[max(0, n - 1):n + 2]))
	if not best:
		return None
	_, v, window = best
	src = [{"title": v.title, "module": "video", "url": v.video_url or ""}]
	return {"found": True, "custom": True, "video": True, "answer": window, "sources": src}


_FETCH_FAIL = ("مقدرناش نجيب الترجمة من يوتيوب من السيرفر ده (يوتيوب بيحجب أغلب سيرفرات الاستضافة)، أو الفيديو مفيهوش ترجمة. "
	"الحل المضمون: الصق نص الترجمة بنفسك في خانة Transcript، أو ارفع ملف ترجمة .srt/.vtt واستخدم زرار Load attached captions.\n"
	"Could not fetch the captions from YouTube from this server (YouTube blocks most hosted servers), or the video has no captions. "
	"The reliable route: paste the transcript text into the Transcript field, or attach an .srt/.vtt caption file and use Load attached captions.")


@frappe.whitelist()
def fetch_video_transcript(docname):
	"""Best-effort pull of a video's captions from YouTube. Fails with a clear bilingual message."""
	if frappe.session.user == "Guest":
		frappe.throw("Not permitted")
	doc = frappe.get_doc("Orbit Chat Video", docname)
	if not frappe.has_permission("Orbit Chat Video", "write", doc):
		frappe.throw("Not permitted")
	vid = video_id(doc.video_url)
	if not vid:
		frappe.throw("الرابط مش رابط يوتيوب صالح. / This is not a valid YouTube link.")
	try:
		from youtube_transcript_api import YouTubeTranscriptApi
	except ImportError:
		frappe.throw("مكتبة youtube-transcript-api مش متسطبة على السيرفر. / youtube-transcript-api is not installed on this server.")
	try:
		api = YouTubeTranscriptApi()
		try:
			fetched = api.fetch(vid, languages=["ar", "en"])
		except Exception:
			tracks = api.list(vid)
			fetched = tracks.find_transcript([t.language_code for t in tracks]).fetch()
		text = parse_captions("\n".join(s.text for s in fetched))
	except Exception:
		frappe.throw(_FETCH_FAIL)
	if not text.strip():
		frappe.throw(_FETCH_FAIL)
	doc.transcript = text
	doc.fetched_at = frappe.utils.now_datetime()
	doc.save(ignore_permissions=True)
	return {"ok": True, "chars": len(text)}


@frappe.whitelist()
def load_caption_file(docname):
	"""Read an attached .srt/.vtt/.txt caption file into the transcript field."""
	if frappe.session.user == "Guest":
		frappe.throw("Not permitted")
	doc = frappe.get_doc("Orbit Chat Video", docname)
	if not frappe.has_permission("Orbit Chat Video", "write", doc):
		frappe.throw("Not permitted")
	files = frappe.get_all("File", filters={"attached_to_doctype": "Orbit Chat Video", "attached_to_name": docname},
		fields=["name", "file_name"], order_by="creation desc")
	pick = next((f for f in files if (f.file_name or "").lower().endswith((".srt", ".vtt", ".txt"))), None)
	if not pick:
		frappe.throw("مفيش ملف ترجمة مرفوع (.srt/.vtt/.txt). ارفع الملف الأول من زرار المرفقات. / No caption file attached (.srt/.vtt/.txt). Attach the file first.")
	content = frappe.get_doc("File", pick.name).get_content()
	if isinstance(content, bytes):
		content = content.decode("utf-8", "ignore")
	text = parse_captions(content)
	if not text.strip():
		frappe.throw("الملف مفيهوش نص ترجمة واضح. / The file has no readable caption text.")
	doc.transcript = text
	doc.fetched_at = frappe.utils.now_datetime()
	doc.save(ignore_permissions=True)
	return {"ok": True, "chars": len(text), "file": pick.file_name}


_AI_SYSTEM = ("You are Orbit Mate, the assistant inside an ERPNext system. "
	"Answer briefly and only about using ERP or ERPNext. If the user writes Arabic, answer in clear Egyptian Arabic; "
	"otherwise answer in English. If you do not know, say you do not know. Never invent steps that do not exist.")

_AI_DOWN = ("خدمة الذكاء الاصطناعي مش متاحة دلوقتي. جرّب تاني بعد شوية.\n"
	"The AI service is unavailable right now. Please try again later.")


def _ai_cfg():
	"""AI settings, only when the user enabled AI answers and pasted a key. Off by default."""
	try:
		doc = frappe.get_single("Orbit Mate Settings")
	except Exception:
		return None
	try:
		key = doc.get_password("api_key")
	except Exception:
		return None
	if not getattr(doc, "enabled", 0) or not key:
		return None
	return doc


def _ai_answer(question):
	"""One call to the single configured provider (Groq). No fallback provider. Only the
	question text and the system prompt leave ERPNext; no customer data or documents."""
	cfg = _ai_cfg()
	if not cfg:
		return None
	try:
		import requests
		r = requests.post(
			"https://api.groq.com/openai/v1/chat/completions",
			headers={"Authorization": "Bearer " + cfg.get_password("api_key")},
			json={
				"model": cfg.model or "llama-3.3-70b-versatile",
				"max_tokens": 500,
				"temperature": 0.3,
				"messages": [
					{"role": "system", "content": _AI_SYSTEM},
					{"role": "user", "content": question},
				],
			},
			timeout=20,
		)
		if r.status_code != 200:
			raise RuntimeError("provider returned status " + str(r.status_code))
		text = (r.json()["choices"][0]["message"]["content"] or "").strip()
	except Exception:
		return {"found": False, "ai_error": True, "answer": _AI_DOWN}
	if not text:
		return None
	return {"found": True, "ai": True, "answer": text}


@frappe.whitelist()
def ask(question, lang=None):
	question = (question or "").strip()[:400]
	ar = (lang or ("ar" if is_arabic(question) else "en")).startswith("ar")
	if not question:
		return {"found": False, "answer": "اكتب سؤالك." if ar else "Type a question."}
	from orbit_desk import work
	conf = work.confirm_answer(question, ar)
	if conf is not None:
		return conf
	custom = _brain_answer(question)
	if custom is not None:
		return {"found": True, "custom": True, "answer": custom}
	pending = work.pending_answer(question, ar)
	if pending is not None:
		return {"found": True, "work": True, "answer": pending}
	txn = work.txn_answer(question, ar)
	if txn is not None:
		return txn
	create = work.create_answer(question, ar)
	if create is not None:
		return create
	video = _video_answer(question)
	if video is not None:
		return video
	hits = search(question)
	if not hits:
		ai = _ai_answer(question)
		if ai is not None:
			return ai
		return {"found": False, "answer": "لم أجد إجابة عن هذا السؤال في التوثيق." if ar else "I did not find anything about this in the documentation."}
	top = hits[0][1]
	tr = _IDX.get("ar", {}).get(str(top.get("i"))) if ar else None
	if tr:
		note = "الشرح من التوثيق الرسمي (ترجمة آلية قد تحتوي على أخطاء، والأصل بالإنجليزية في المصدر):"
		return {"found": True, "translated": True, "answer": note + "\n" + tr["x"], "module": top["m"], "title": top["t"], "title_ar": tr["t"],
			"sources": [{"title": h["t"], "module": h["m"], "url": h["u"]} for _, h in hits]}
	note = "الشرح من التوثيق الرسمي (بالإنجليزية):" if ar else "From the official documentation:"
	return {"found": True, "answer": note + "\n" + top["x"], "module": top["m"], "title": top["t"],
		"sources": [{"title": h["t"], "module": h["m"], "url": h["u"]} for _, h in hits]}
