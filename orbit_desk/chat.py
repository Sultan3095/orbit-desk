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
	"اجازه": "leave", "اجازات": "leave", "راتب": "salary payroll", "رواتب": "salary payroll", "حضور": "attendance", "انصراف": "attendance",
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


@frappe.whitelist()
def ask(question, lang=None):
	question = (question or "").strip()[:400]
	ar = (lang or ("ar" if is_arabic(question) else "en")).startswith("ar")
	if not question:
		return {"found": False, "answer": "اكتب سؤالك." if ar else "Type a question."}
	hits = search(question)
	if not hits:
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
