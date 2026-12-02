"""Orbit Mate pending-work assistant: answers about the logged-in user's open ToDos,
creates ToDos / Notes / Customers / Leads from chat after an explicit yes, and builds
the daily morning summary. Everything runs under the session user's own ERPNext
permissions; nothing leaves ERPNext; documents are created as drafts, never submitted."""
import json
import re

import frappe
from frappe.utils import add_to_date, getdate, get_datetime, now_datetime, nowdate

_YES = {"أيوه", "ايوه", "نعم", "اه", "آه", "تمام", "ماشي", "اوكي", "أوكي", "اكيد", "أكيد",
	"yes", "y", "ok", "okay", "sure", "نعم اعملها", "اعملها", "اتفضل"}
_NO = {"لا", "لأ", "بلاش", "no", "nope", "cancel", "الغي", "ألغي", "الغاء", "إلغاء", "متعملهاش"}

_PENDING_KEY = "orbit_mate_pending:{u}"
_BRIEF_KEY = "orbit_mate_brief:{u}"
_BRIEF_SHOWN = "orbit_mate_brief_shown:{u}:{d}"


def _store_set(holder, payload, ttl_sec):
	"""DB-backed short-lived state (a DocType row), so it survives across web requests and
	behaves transactionally in tests. Payload is a string; expiry is checked on read."""
	expires = add_to_date(now_datetime(), seconds=ttl_sec)
	if frappe.db.exists("Orbit Chat Pending", holder):
		frappe.db.set_value("Orbit Chat Pending", holder, {"payload": payload, "expires_at": expires})
	else:
		frappe.get_doc({"doctype": "Orbit Chat Pending", "holder": holder, "payload": payload,
			"expires_at": expires}).insert(ignore_permissions=True)


def _store_get(holder):
	row = frappe.db.get_value("Orbit Chat Pending", holder, ["payload", "expires_at"], as_dict=True)
	if not row:
		return None
	if row.expires_at and get_datetime(row.expires_at) < now_datetime():
		_store_del(holder)
		return None
	return row.payload


def _store_del(holder):
	if frappe.db.exists("Orbit Chat Pending", holder):
		frappe.delete_doc("Orbit Chat Pending", holder, ignore_permissions=True, force=True)

# document types Orbit Mate can create from one chat line, and the field it fills
_CREATE_TYPES = {
	"todo": {"doctype": "ToDo", "field": "description", "ar": "مهمة", "en": "ToDo"},
	"note": {"doctype": "Note", "field": "title", "ar": "ملاحظة", "en": "Note"},
	"customer": {"doctype": "Customer", "field": "customer_name", "ar": "عميل", "en": "Customer"},
	"lead": {"doctype": "Lead", "field": "lead_name", "ar": "عميل محتمل", "en": "Lead"},
}

_PENDING_RE = re.compile(
	"^(مهامي|مهام|المهام|عندي ايه|ايه اللي عليا|اللي عليا|المطلوب مني|ايه المطلوب|معلقة|معلق|"
	"المهام المعلقة|مهامي المعلقة|مهامي المعلقه|عندي كام مهمة|ملخص|ملخص النهارده|ملخص اليوم|"
	"pending|my todos?|my tasks?|todo list|task list|what'?s pending|what do i have|summary|today'?s summary)[؟?!\s]*$", re.I)

_CREATE_RES = [
	# ToDo: remind me / اعمل مهمة / ذكرني
	("todo", re.compile("^(?:ذكرني|فكرني)(?:\s+ان(?:ي)?|\s+ب)?\s*[:\-]?\s*(.+)$")),
	("todo", re.compile("^(?:اعمل|ضيف|أضف|اضف|سجل|انشئ)\s+(?:لي\s+)?(?:مهمة|مهمه|تاسك|تذكير|todo|task)\s*[:\-]?\s*(.+)$", re.I)),
	("todo", re.compile("^remind me to\s+(.+)$", re.I)),
	("todo", re.compile("^(?:create|add|make)\s+(?:a\s+)?(?:todo|task|reminder)\s*[:\-]?\s*(.+)$", re.I)),
	# Note
	("note", re.compile("^(?:اعمل|ضيف|أضف|اضف|سجل|اكتب)\s+(?:ملاحظة|ملاحظه|نوت|note)\s*[:\-]?\s*(.+)$", re.I)),
	("note", re.compile("^(?:create|add|write)\s+(?:a\s+)?note\s*[:\-]?\s*(.+)$", re.I)),
	# Lead before Customer: "عميل محتمل" starts with عميل
	("lead", re.compile("^(?:اعمل|ضيف|أضف|اضف|سجل|انشئ)\s+(?:عميل محتمل|ليد|lead)\s+(?:جديد\s+)?(?:اسمه\s+)?[:\-]?\s*(.+)$", re.I)),
	("lead", re.compile("^(?:create|add)\s+(?:a\s+)?(?:new\s+)?lead\s+(?:named\s+)?[:\-]?\s*(.+)$", re.I)),
	# Customer
	("customer", re.compile("^(?:اعمل|ضيف|أضف|اضف|سجل|انشئ)\s+(?:عميل|كستمر|customer)\s+(?:جديد\s+)?(?:اسمه\s+)?[:\-]?\s*(.+)$", re.I)),
	("customer", re.compile("^(?:create|add)\s+(?:a\s+)?(?:new\s+)?customer\s+(?:named\s+)?[:\-]?\s*(.+)$", re.I)),
]


def _norm(q):
	return re.sub(r"\s+", " ", (q or "").strip())


def _open_todos(user):
	"""Open ToDos on the user's plate, read under their own permissions."""
	rows = frappe.get_list(
		"ToDo",
		filters={"status": "Open"},
		or_filters=[{"allocated_to": user}, {"owner": user}],
		fields=["name", "description", "date", "priority", "modified"],
		order_by="date asc, modified desc",
		limit_page_length=50,
		ignore_permissions=False,
	)
	return rows


def _fmt_todo(r, ar):
	desc = re.sub(r"<[^>]+>", "", r.description or "").strip().split("\n")[0][:80]
	due = ""
	if r.date:
		d = getdate(r.date)
		if d < getdate(nowdate()):
			due = " (متأخرة من %s)" % d if ar else " (overdue since %s)" % d
		elif d == getdate(nowdate()):
			due = " (النهارده)" if ar else " (today)"
		else:
			due = " (%s)" % d
	return desc + due


def build_summary(user, ar=True):
	"""Lines for the pending-work answer and the morning summary."""
	try:
		rows = _open_todos(user)
	except frappe.PermissionError:
		return None
	today = getdate(nowdate())
	overdue = [r for r in rows if r.date and getdate(r.date) < today]
	duetoday = [r for r in rows if r.date and getdate(r.date) == today]
	return {"total": len(rows), "overdue": len(overdue), "due_today": len(duetoday), "top": rows[:5]}


def _summary_text(s, ar):
	if s is None:
		return ("معندكش صلاحية تشوف الـ ToDos." if ar else "You do not have permission to view ToDos.")
	if s["total"] == 0:
		return ("مفيش مهام مفتوحة عليك. يومك فاضي ✅" if ar else "No open ToDos on your plate. All clear ✅")
	if ar:
		head = "عندك %d مهمة مفتوحة" % s["total"]
		if s["overdue"]:
			head += " (%d متأخرة)" % s["overdue"]
		if s["due_today"]:
			head += " (%d النهارده)" % s["due_today"]
	else:
		head = "You have %d open ToDo(s)" % s["total"]
		if s["overdue"]:
			head += " (%d overdue)" % s["overdue"]
		if s["due_today"]:
			head += " (%d today)" % s["due_today"]
	lines = [head + ":"] + ["- " + _fmt_todo(r, ar) for r in s["top"]]
	if s["total"] > len(s["top"]):
		lines.append(("... و%d تانية" % (s["total"] - len(s["top"]))) if ar else ("... and %d more" % (s["total"] - len(s["top"]))))
	return "\n".join(lines)


def pending_answer(question, ar):
	"""Answer 'what is pending for me' from live ERPNext data, or None if not that intent."""
	if not frappe.db.exists("DocType", "ToDo") or not _PENDING_RE.match(_norm(question)):
		return None
	if re.match("^(ملخص|ملخص النهارده|ملخص اليوم|summary|today'?s summary)[؟?!\s]*$", _norm(question), re.I):
		return _brief_text(ar, live=True)
	s = build_summary(frappe.session.user, ar)
	return _summary_text(s, ar)


def _match_create(question):
	q = _norm(question)
	for kind, rx in _CREATE_RES:
		m = rx.match(q)
		if m:
			return kind, m.group(1).strip().strip(".،!")
	return None, None


def _preview(kind, text, ar):
	meta = _CREATE_TYPES[kind]
	label = meta["ar"] if ar else meta["en"]
	if ar:
		return text, 'هعمل %s: "%s". أعملها؟' % (label, text)
	return text, 'I will create %s: "%s". Create it?' % (label, text)


def _create_doc(kind, text, user):
	"""Insert the document as the session user, under their permissions, as a draft. Never submitted."""
	meta = _CREATE_TYPES[kind]
	data = {"doctype": meta["doctype"]}
	if kind == "todo":
		data["description"] = text
		data["allocated_to"] = user
	elif kind == "note":
		parts = [p.strip() for p in re.split(r"\s+-\s+|\n", text, maxsplit=1)]
		data["title"] = parts[0][:140]
		if len(parts) > 1:
			data["content"] = parts[1]
	elif kind == "customer":
		data["customer_name"] = text[:140]
		# mandatory link fields: fall back to the site's root groups
		data["customer_group"] = _leaf_group("Customer Group")
		data["territory"] = _leaf_group("Territory")
	else:
		data[meta["field"]] = text[:140]
	doc = frappe.get_doc(data)
	doc.insert(ignore_permissions=False)  # session user's permissions decide; docstatus stays 0 (draft)
	return doc



# ---------------- transactions (Quotation, Sales Order/Invoice, Purchase Order/Invoice, Payment Entry) ----------------

_AR_DIG = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

TXN_TYPES = {
	"quotation": {"doctype": "Quotation", "party": "customer", "party_field": "party_name", "party_type": "Customer",
		"ar": "عرض سعر", "en": "Quotation", "extra": {"quotation_to": "Customer"}},
	"sales_order": {"doctype": "Sales Order", "party": "customer", "party_field": "customer", "party_type": "Customer",
		"ar": "طلب بيع", "en": "Sales Order"},
	"sales_invoice": {"doctype": "Sales Invoice", "party": "customer", "party_field": "customer", "party_type": "Customer",
		"ar": "فاتورة مبيعات", "en": "Sales Invoice"},
	"purchase_order": {"doctype": "Purchase Order", "party": "supplier", "party_field": "supplier", "party_type": "Supplier",
		"ar": "طلب شراء", "en": "Purchase Order"},
	"purchase_invoice": {"doctype": "Purchase Invoice", "party": "supplier", "party_field": "supplier", "party_type": "Supplier",
		"ar": "فاتورة مشتريات", "en": "Purchase Invoice"},
	"payment": {"doctype": "Payment Entry", "ar": "سند قبض", "en": "Payment Entry"},
}

_TXN_WORDS = [
	("quotation", "(?:عرض سعر|عرض أسعار|عرض اسعار|quotation|quote)"),
	("sales_order", "(?:طلب بيع|أمر بيع|امر بيع|sales order)"),
	("sales_invoice", "(?:فاتورة مبيعات|فاتورة بيع|فاتورة|sales invoice|invoice)"),
	("purchase_order", "(?:طلب شراء|أمر شراء|امر شراء|purchase order)"),
	("purchase_invoice", "(?:فاتورة مشتريات|فاتورة شراء|purchase invoice)"),
	("payment", "(?:سند قبض|سند صرف|دفعة|payment)"),
]
_TXN_RE = re.compile("^(?:اعمل|ضيف|أضف|اضف|سجل|انشئ|create|add|make)\s+(?:لي\s+|a\s+|an\s+)?(" +
	"|".join(w for _, w in _TXN_WORDS) + ")\s*[:\-]?\s*(.*)$", re.I)
_KIND_OF = {w: k for k, words in _TXN_WORDS for w in [words]}


def _num(t):
	t = (t or "").translate(_AR_DIG).replace(",", "").strip()
	try:
		f = float(t)
		return int(f) if f == int(f) else f
	except ValueError:
		return None


def _txn_kind(word):
	w = word.lower()
	for k, words in _TXN_WORDS:
		if re.fullmatch(words, w, re.I):
			return k
	return None


def _split_items(text):
	parts = re.split("\s+و\s+|\s+و(?=صنف|item)|[،,;\n]", text or "", flags=re.I)
	return [p.strip() for p in parts if p.strip()]


def _parse_item(chunk):
	"""'صنف أ 2×100', 'صنف ب كمية 2 سعر 100', 'item C qty 2 rate 100' -> dict or None."""
	c = chunk.strip()
	qty = rate = None
	m = re.search("([0-9٠-٩]+(?:[.,][0-9٠-٩]+)?)\s*[x×]\s*([0-9٠-٩]+(?:[.,][0-9٠-٩]+)?)", c)
	if m:
		qty, rate = _num(m.group(1)), _num(m.group(2))
		c = (c[:m.start()] + c[m.end():]).strip()
	else:
		mq = re.search("(?:كمية|عدد|qty)\s*[:=]?\s*([0-9٠-٩]+(?:[.,][0-9٠-٩]+)?)", c)
		if mq:
			qty = _num(mq.group(1))
			c = (c[:mq.start()] + c[mq.end():]).strip()
		mr = re.search("(?:سعر|بسعر|rate|price|بـ)\s*[:=]?\s*([0-9٠-٩]+(?:[.,][0-9٠-٩]+)?)", c)
		if mr:
			rate = _num(mr.group(1))
			c = (c[:mr.start()] + c[mr.end():]).strip()
	name = re.sub("^(?:صنف|item)\s+", "", c).strip(" .:،-")
	if not name:
		return None
	return {"item": name, "qty": qty, "rate": rate}


def _parse_party_items(rest):
	"""'لشركة النور: صنف أ 2×100' / 'for ACME: item A 2x100' -> (party, items_text)."""
	rest = (rest or "").strip()
	party = None
	m = re.match("(?:لـ|ل|لـل|for|to)\s*(.+?)(?=\s*[:،]|\s+بـ?صنف|$)", rest, re.I)
	if m:
		party = m.group(1).strip(" .:،-")
		rest = rest[m.end():].lstrip(" :،-")
	return party, rest


def _resolve_item(name):
	"""Existing Item by code or name; returns item_code or None."""
	if frappe.db.exists("Item", name):
		return name
	by_name = frappe.db.get_value("Item", {"item_name": name}, "name")
	if by_name:
		return by_name
	like = frappe.get_all("Item", filters={"item_name": ["like", "%" + name + "%"]}, pluck="name", limit_page_length=1)
	return like[0] if like else None


def _item_price(item_code, selling=True):
	lt = "Item Price"
	fl = {"item_code": item_code, "selling": 1 if selling else 0}
	return frappe.db.get_value(lt, fl, "price_list_rate")


def _txn_missing(pend):
	missing = []
	if pend["kind"] == "payment":
		if not pend.get("party"):
			missing.append("party")
		if not pend.get("amount"):
			missing.append("amount")
	else:
		if not pend.get("party"):
			missing.append("party")
		if not pend["items"]:
			missing.append("items")
		for i, it in enumerate(pend["items"]):
			if not it.get("item_code"):
				missing.append("item_resolve:%d" % i)
			elif it.get("qty") is None:
				missing.append("qty:%d" % i)
			elif it.get("rate") is None and not it.get("priced"):
				missing.append("rate:%d" % i)
	if pend.get("offer_party") and "party" in missing:
		missing = ["party_create:" + pend["offer_party"]] + [m for m in missing if m != "party"]
	return missing


def _ask_for(field, pend, ar):
	meta = TXN_TYPES[pend["kind"]]
	if field.startswith("party_create:"):
		pt, name = field.split(":", 1)[1].split("|", 1)
		label = "عميل" if pt == "Customer" else "مورد"
		return ("'%s' مش موجود عندك. أعمله %s جديد؟ (أيوه/لا)" % (name, label)) if ar else \
			("'%s' does not exist. Create a new %s? (yes/no)" % (name, pt))
	if field == "party":
		if pend["kind"] == "payment":
			return ("السند ده من مين / لمين؟ (اسم العميل أو المورد)" if ar else "Who is the payment from/to? (Customer or Supplier name)")
		label = "العميل" if meta["party"] == "customer" else "المورد"
		return ("لمين %s؟ (اسم %s)" % (meta["ar"], label)) if ar else ("Who is the %s for? (%s name)" % (meta["en"], meta["party"]))
	if field == "amount":
		return ("بكام السند؟ (المبلغ)" if ar else "How much is the payment? (amount)")
	if field == "items":
		return ("فيه ايه في %s؟ اكتب كل صنف مع الكمية والسعر، مثال: صنف أ 2×100" % meta["ar"]) if ar else \
			("What is in the %s? Write each item with qty and rate, e.g. item A 2x100" % meta["en"])
	if field.startswith("item_resolve:"):
		it = pend["items"][int(field.split(":")[1])]
		return ("الصنف '%s' مش موجود عندك. أعمله صنف جديد؟ (أيوه/لا)" % it["item"]) if ar else \
			("Item '%s' does not exist. Create it as a new Item? (yes/no)" % it["item"])
	if field.startswith("qty:"):
		it = pend["items"][int(field.split(":")[1])]
		return ("كام قطعة من '%s'؟" % it["item"]) if ar else ("How many of '%s'?" % it["item"])
	if field.startswith("rate:"):
		it = pend["items"][int(field.split(":")[1])]
		return ("سعر الواحدة من '%s' كام؟" % it["item"]) if ar else ("Unit price of '%s'?" % it["item"])
	return None


def _txn_preview(pend, ar):
	meta = TXN_TYPES[pend["kind"]]
	label = meta["ar"] if ar else meta["en"]
	if pend["kind"] == "payment":
		direction = ("قبض من" if pend.get("receive", True) else "صرف لـ") if ar else ("Receive from" if pend.get("receive", True) else "Pay to")
		lines = ["هعمل سند %s (مسودة، مش معتمد):" % ("قبض" if pend.get("receive", True) else "صرف") if ar else
			"I will create a %s Payment Entry (draft, not submitted):" % ("Receive" if pend.get("receive", True) else "Pay"),
			"%s: %s" % (direction, pend["party"]),
			("المبلغ: %s" if ar else "Amount: %s") % pend["amount"],
			"أعمله؟" if ar else "Create it?"]
		return "\n".join(lines)
	lines = ["هعمل %s (مسودة، مش معتمد):" % label if ar else "I will create a %s (draft, not submitted):" % label]
	lines.append(("العميل: " if meta["party"] == "customer" else "المورد: ") + pend["party"] if ar else
		("%s: " % meta["party_type"]) + pend["party"])
	total = 0
	for it in pend["items"]:
		amount = (it["qty"] or 0) * (it.get("rate") or 0)
		total += amount
		lines.append("- %s: %s × %s = %s" % (it.get("item_code") or it["item"], it["qty"], it.get("rate"), amount))
	lines.append(("الإجمالي: %s" % total) if ar else ("Total: %s" % total))
	lines.append("أعملها؟" if ar else "Create it?")
	return "\n".join(lines)


def _company():
	return (frappe.defaults.get_user_default("Company") or frappe.defaults.get_global_default("company")
		or frappe.db.get_value("Company", {}, "name"))


def _txn_create(pend, user):
	meta = TXN_TYPES[pend["kind"]]
	if pend["kind"] == "payment":
		company = _company()
		payment_type = "Receive" if pend.get("receive", True) else "Pay"
		doc = frappe.get_doc({
			"doctype": "Payment Entry",
			"payment_type": payment_type,
			"party_type": pend.get("party_type") or "Customer",
			"party": pend["party"],
			"company": company,
			"paid_amount": pend["amount"],
			"received_amount": pend["amount"],
		})
		# accounts come from the company defaults; refuse clearly when they are not set up
		company_doc = frappe.get_cached_doc("Company", company)
		bank = company_doc.default_cash_account or company_doc.default_bank_account
		if payment_type == "Receive":
			doc.paid_from = company_doc.default_receivable_account
			doc.paid_to = bank
		else:
			doc.paid_from = bank
			doc.paid_to = company_doc.default_payable_account
		if not doc.paid_from or not doc.paid_to:
			frappe.throw("حسابات القبض/الصرف الافتراضية مش متظبطة في الشركة. ظبطها الأول في إعدادات الشركة. / Default payment accounts are not set on the Company. Set them in Company settings first.")
		doc.insert(ignore_permissions=False)  # draft (docstatus 0); never submitted from chat
		return doc
	items = []
	for it in pend["items"]:
		row = {"item_code": it["item_code"], "qty": it["qty"]}
		if it.get("rate") is not None:
			row["rate"] = it["rate"]
		items.append(row)
	data = {"doctype": meta["doctype"], meta["party_field"]: pend["party"], "items": items}
	data["company"] = _company()
	cur = frappe.get_cached_value("Company", data["company"], "default_currency")
	if cur:
		data["currency"] = cur
	if meta["doctype"] in ("Quotation", "Sales Order", "Sales Invoice"):
		pl = (frappe.db.get_single_value("Selling Settings", "selling_price_list")
			or frappe.db.get_value("Price List", {"selling": 1, "enabled": 1}, "name"))
		if pl:
			data["selling_price_list"] = pl
			data["price_list_currency"] = frappe.db.get_value("Price List", pl, "currency") or cur
			data["plc_conversion_rate"] = 1
	data.update(meta.get("extra") or {})
	if meta["doctype"] == "Sales Order":
		data["delivery_date"] = nowdate()
	if meta["doctype"] == "Purchase Order":
		data["schedule_date"] = nowdate()
	doc = frappe.get_doc(data)
	doc.insert(ignore_permissions=False)  # session user's permissions; docstatus stays 0 (draft)
	return doc


def txn_answer(question, ar):
	"""Start a transaction draft from one sentence. Returns a result dict or None."""
	if frappe.session.user == "Guest":
		return None
	m = _TXN_RE.match(_norm(question))
	if not m:
		return None
	kind = _txn_kind(m.group(1))
	if not kind:
		return None
	meta = TXN_TYPES[kind]
	if not frappe.db.exists("DocType", meta["doctype"]):
		return None
	if not frappe.has_permission(meta["doctype"], "create"):
		return {"found": True, "action_error": True,
			"answer": ("مش مسموح ليك تعمل %s." % meta["ar"]) if ar else ("You are not allowed to create a %s." % meta["en"])}
	rest = m.group(2)
	pend = {"kind": kind, "items": [], "stage": "collect"}
	if kind == "payment":
		pend["receive"] = not bool(re.match("(?:سند صرف|دفعة صرف|pay)", m.group(1), re.I))
		party, rest2 = _parse_party_items(rest)
		if re.match("^(?:من|from)\s+", rest, re.I):
			party = re.sub("^(?:من|from)\s+", "", rest, re.I)
			ma = re.search("(?:مبلغ|amount)?\s*([0-9٠-٩]+(?:[.,][0-9٠-٩]+)?)\s*(?:جنيه|ج|EGP|EGP|\$)?\s*$", party, re.I)
			pend["amount"] = None
			if ma:
				pend["amount"] = _num(ma.group(1))
				party = party[:ma.start()].strip(" .:،-")
			pend["party"] = party or None
		else:
			party, rest2 = _parse_party_items(rest)
			ma = re.search("([0-9٠-٩]+(?:[.,][0-9٠-٩]+)?)\s*(?:جنيه|ج|EGP|\$)?\s*$", rest2 or "", re.I)
			pend["amount"] = _num(ma.group(1)) if ma else None
			if ma:
				rest2 = rest2[:ma.start()]
			pend["party"] = party or (rest2.strip(" .:،-") or None)
	else:
		party, items_text = _parse_party_items(rest)
		pend["party"] = party
		if party:
			found = _resolve_party(meta["party_type"], party)
			if found:
				pend["party"] = found
			else:
				pend["party"] = None
				pend["offer_party"] = meta["party_type"] + "|" + re.sub("^(?:العميل|المورد|عميل|مورد|customer|supplier)\\s+", "", party, flags=re.I).strip(" .:،-")
		for chunk in _split_items(items_text):
			it = _parse_item(chunk)
			if it:
				code = _resolve_item(it["item"])
				it["item_code"] = code
				if code and it["rate"] is None:
					price = _item_price(code, selling=meta["party"] == "customer")
					if price:
						it["rate"] = price
						it["priced"] = True
				pend["items"].append(it)
		# party must exist; if not, we offer to create it inside the confirm flow
	if pend["kind"] == "payment" and pend.get("party"):
		found = _resolve_party("Customer", pend["party"])
		pt = "Customer"
		if not found:
			found = _resolve_party("Supplier", pend["party"])
			pt = "Supplier"
		if found:
			pend["party"] = found
			pend["party_type"] = pt
		else:
			pend["offer_party"] = "Customer|" + pend["party"]
			pend["party"] = None
	missing = _txn_missing(pend)
	if pend.get("offer_party"):
		missing = ["party_create:" + pend["offer_party"]] + [m for m in missing if m != "party"]
	pend["missing"] = missing
	if not missing:
		pend["stage"] = "confirm"
	_store_set(_PENDING_KEY.format(u=frappe.session.user), json.dumps(pend), 600)
	if missing:
		q = _ask_for(missing[0], pend, ar)
		head = ""
		if pend.get("party") or pend["kind"] == "payment":
			head = ""
		return {"found": True, "confirm": True, "answer": (head + q)}
	return {"found": True, "confirm": True, "answer": _txn_preview(pend, ar)}

def _cancel(ar):
	_store_del(_PENDING_KEY.format(u=frappe.session.user))
	return {"found": True, "action_done": False,
		"answer": "تمام، مفيش حاجة اتعملت." if ar else "Okay, nothing was created."}


def _resolve_party(party_type, name):
	name = re.sub("^(?:العميل|المورد|عميل|مورد|customer|supplier)\s+", "", (name or "").strip(), flags=re.I).strip(" .:،-")
	if not name:
		return None
	if frappe.db.exists(party_type, name):
		return name
	field = "customer_name" if party_type == "Customer" else "supplier_name"
	found = frappe.db.get_value(party_type, {field: name}, "name")
	if found:
		return found
	like = frappe.get_all(party_type, filters={field: ["like", "%" + name + "%"]}, pluck="name", limit_page_length=1)
	return like[0] if like else None


def _leaf_group(doctype):
	"""A usable non-group node of a tree doctype; create one under the root if the site only has the root."""
	leaf = frappe.db.get_value(doctype, {"is_group": 0}, "name")
	if leaf:
		return leaf
	root = frappe.db.get_value(doctype, {"is_group": 1}, "name")
	if not root:
		return None
	field = {"Item Group": "item_group_name", "Customer Group": "customer_group_name",
		"Territory": "territory_name", "Supplier Group": "supplier_group_name"}.get(doctype)
	parent_field = "parent_" + frappe.scrub(doctype)
	doc = frappe.get_doc({"doctype": doctype, field: "General", parent_field: root, "is_group": 0})
	doc.insert(ignore_permissions=True)
	return doc.name


def _create_party(party_type, name):
	if party_type == "Supplier":
		doc = frappe.get_doc({"doctype": "Supplier", "supplier_name": name[:140],
			"supplier_group": _leaf_group("Supplier Group")})
	else:
		doc = frappe.get_doc({"doctype": "Customer", "customer_name": name[:140],
			"customer_group": _leaf_group("Customer Group"),
			"territory": _leaf_group("Territory")})
	doc.insert(ignore_permissions=False)
	return doc


def _create_item(name):
	uom = "Nos" if frappe.db.exists("UOM", "Nos") else frappe.db.get_value("UOM", {}, "name")
	doc = frappe.get_doc({"doctype": "Item", "item_code": name[:140], "item_name": name[:140],
		"item_group": _leaf_group("Item Group"),
		"stock_uom": uom, "is_stock_item": 0})
	doc.insert(ignore_permissions=False)
	return doc


def _txn_step(question, pend, ar):
	"""Continue a transaction draft: fill missing fields, create missing parties/items, confirm, insert."""
	key = _PENDING_KEY.format(u=frappe.session.user)
	q = _norm(question)
	ql = q.lower()
	if ql in {n.lower() for n in _NO} or ql in ("cancel", "الغاء", "إلغاء"):
		return _cancel(ar)
	yes = ql in {y.lower() for y in _YES}
	meta = TXN_TYPES[pend["kind"]]
	if pend["stage"] == "confirm":
		if not yes:
			return {"found": True, "confirm": True,
				"answer": ("أعملها؟ (أيوه/لا)" if ar else "Create it? (yes/no)") + "\n" + _txn_preview(pend, ar)}
		try:
			doc = _txn_create(pend, frappe.session.user)
		except frappe.PermissionError:
			_store_del(key)
			return {"found": True, "action_error": True,
				"answer": ("مش مسموح ليك تعمل %s. اسأل مدير النظام يديك الصلاحية." % meta["ar"])
					if ar else ("You are not allowed to create a %s. Ask your system manager for access." % meta["en"])}
		except Exception as e:
			_store_del(key)
			return {"found": True, "action_error": True,
				"answer": ("مقدرتش أعملها: %s" % str(e)[:150]) if ar else ("Could not create it: %s" % str(e)[:150])}
		_store_del(key)
		label = meta["ar"] if ar else meta["en"]
		ans = ("تم ✅ عملت %s: %s (مسودة باسمك، مش معتمدة)." % (label, doc.name)) if ar else \
			("Done ✅ Created %s: %s (draft in your name, not submitted)." % (label, doc.name))
		return {"found": True, "action_done": True, "answer": ans,
			"sources": [{"title": doc.name, "module": meta["doctype"], "url": "/app/%s/%s" % (frappe.scrub(meta["doctype"]), doc.name)}]}

	# stage == collect: the message fills the first missing field
	missing = pend.get("missing") or _txn_missing(pend)
	if not missing:
		pend["stage"] = "confirm"
		_store_set(key, json.dumps(pend), 600)
		return {"found": True, "confirm": True, "answer": _txn_preview(pend, ar)}
	field = missing[0]
	if field == "party":
		if yes:
			return {"found": True, "confirm": True, "answer": _ask_for("party", pend, ar)}
		pt = "Customer"
		if pend["kind"] == "payment":
			name = re.sub("^(?:من|لـ|ل|from|to)\s+", "", q, flags=re.I)
			pt = "Customer"
			found = _resolve_party("Customer", name)
			if not found:
				f2 = _resolve_party("Supplier", name)
				if f2:
					found, pt = f2, "Supplier"
		else:
			name = re.sub("^(?:لـ|ل|for|to)\s+", "", q, flags=re.I)
			pt = meta["party_type"]
			found = _resolve_party(pt, name)
		if found:
			pend["party"] = found
			if pend["kind"] == "payment":
				pend["party_type"] = pt
		else:
			# offer to create the missing party
			pend["missing"] = ["party_create:%s|%s" % (pt, name)] + missing[1:]
			_store_set(key, json.dumps(pend), 600)
			label = "عميل" if pt == "Customer" else "مورد"
			ask = ("'%s' مش موجود عندك. أعمله %s جديد؟ (أيوه/لا)" % (name, label)) if ar else \
				("'%s' does not exist. Create a new %s? (yes/no)" % (name, pt))
			return {"found": True, "confirm": True, "answer": ask}
	elif field.startswith("party_create:"):
		pt, name = field.split(":", 1)[1].split("|", 1)
		if not yes:
			return _cancel(ar)
		try:
			doc = _create_party(pt, name)
		except Exception as e:
			_store_del(key)
			return {"found": True, "action_error": True,
				"answer": ("مقدرتش أعمله: %s" % str(e)[:150]) if ar else ("Could not create it: %s" % str(e)[:150])}
		pend["party"] = doc.name
		if pend["kind"] == "payment":
			pend["party_type"] = pt
	elif field == "amount":
		n = _num(q)
		if n is None:
			return {"found": True, "confirm": True, "answer": _ask_for("amount", pend, ar)}
		pend["amount"] = n
	elif field == "items":
		for chunk in _split_items(q):
			it = _parse_item(chunk)
			if it:
				code = _resolve_item(it["item"])
				it["item_code"] = code
				if code and it["rate"] is None:
					price = _item_price(code, selling=(pend["kind"] != "payment" and meta.get("party") == "customer"))
					if price:
						it["rate"] = price
						it["priced"] = True
				pend["items"].append(it)
		if not pend["items"]:
			return {"found": True, "confirm": True, "answer": _ask_for("items", pend, ar)}
	elif field.startswith("item_resolve:"):
		idx = int(field.split(":")[1])
		if not yes:
			return _cancel(ar)
		try:
			doc = _create_item(pend["items"][idx]["item"])
		except Exception as e:
			_store_del(key)
			return {"found": True, "action_error": True,
				"answer": ("مقدرتش أعمل الصنف: %s" % str(e)[:150]) if ar else ("Could not create the item: %s" % str(e)[:150])}
		pend["items"][idx]["item_code"] = doc.name
		pend["items"][idx]["item"] = doc.name
	elif field.startswith(("qty:", "rate:")):
		kind_f, idx = field.split(":")
		n = _num(q)
		if n is None:
			return {"found": True, "confirm": True, "answer": _ask_for(field, pend, ar)}
		pend["items"][int(idx)][kind_f] = n
	if pend["kind"] == "payment" and pend.get("party"):
		found = _resolve_party("Customer", pend["party"])
		pt = "Customer"
		if not found:
			found = _resolve_party("Supplier", pend["party"])
			pt = "Supplier"
		if found:
			pend["party"] = found
			pend["party_type"] = pt
		else:
			pend["offer_party"] = "Customer|" + pend["party"]
			pend["party"] = None
	missing = _txn_missing(pend)
	if pend.get("offer_party"):
		missing = ["party_create:" + pend["offer_party"]] + [m for m in missing if m != "party"]
	pend["missing"] = missing
	if missing:
		_store_set(key, json.dumps(pend), 600)
		return {"found": True, "confirm": True, "answer": _ask_for(missing[0], pend, ar)}
	pend["stage"] = "confirm"
	_store_set(key, json.dumps(pend), 600)
	return {"found": True, "confirm": True, "answer": _txn_preview(pend, ar)}


def confirm_answer(question, ar):
	"""Handle a pending create confirmation. Returns a result dict or None."""
	key = _PENDING_KEY.format(u=frappe.session.user)
	raw = _store_get(key)
	if not raw:
		return None
	q = _norm(question).lower()
	try:
		pend = json.loads(raw)
	except Exception:
		_store_del(key)
		return None
	if "stage" in pend:
		return _txn_step(question, pend, ar)
	if q in {y.lower() for y in _YES}:
		_store_del(key)
		kind, text = pend["kind"], pend["text"]
		try:
			doc = _create_doc(kind, text, frappe.session.user)
		except frappe.PermissionError:
			return {"found": True, "action_error": True,
				"answer": ("مش مسموح ليك تعمل %s. اسأل مدير النظام يديك الصلاحية." % _CREATE_TYPES[kind]["ar"])
					if ar else ("You are not allowed to create a %s. Ask your system manager for access." % _CREATE_TYPES[kind]["en"])}
		except Exception as e:
			return {"found": True, "action_error": True,
				"answer": ("مقدرتش أعملها: %s" % str(e)[:120]) if ar else ("Could not create it: %s" % str(e)[:120])}
		meta = _CREATE_TYPES[kind]
		label = meta["ar"] if ar else meta["en"]
		if ar:
			ans = "تم ✅ عملت %s: %s (اتسجلت باسمك)." % (label, doc.name)
		else:
			ans = "Done ✅ Created %s: %s (draft in your name, not submitted)." % (label, doc.name)
		return {"found": True, "action_done": True, "answer": ans,
			"sources": [{"title": doc.name, "module": meta["doctype"], "url": "/app/%s/%s" % (frappe.scrub(meta["doctype"]), doc.name)}]}
	if q in {n.lower() for n in _NO}:
		return _cancel(ar)
	return None


def create_answer(question, ar):
	"""Offer to create a ToDo/Note/Customer/Lead, waiting for the user's yes. Returns a result dict or None."""
	if frappe.session.user == "Guest":
		return None
	kind, text = _match_create(question)
	if not kind or not text:
		return None
	meta = _CREATE_TYPES[kind]
	if not frappe.db.exists("DocType", meta["doctype"]):
		return None
	if not frappe.has_permission(meta["doctype"], "create"):
		return {"found": True, "action_error": True,
			"answer": ("مش مسموح ليك تعمل %s." % meta["ar"]) if ar else ("You are not allowed to create a %s." % meta["en"])}
	text, ask_text = _preview(kind, text, ar)
	_store_set(_PENDING_KEY.format(u=frappe.session.user), json.dumps({"kind": kind, "text": text}), 300)
	return {"found": True, "confirm": True, "answer": ask_text}


def _brief_text(ar, live=False):
	"""Morning summary text for the session user. Uses the scheduler's cached brief when present."""
	user = frappe.session.user
	if not live:
		cached = _store_get(_BRIEF_KEY.format(u=user))
		if cached:
			return cached
	s = build_summary(user, ar)
	if s is None:
		return None
	if ar:
		greet = "صباح الخير ☀️ ملخص مهامك النهارده:\n"
	else:
		greet = "Good morning ☀️ Your ToDo summary for today:\n"
	return greet + _summary_text(s, ar)


def daily_briefs():
	"""Scheduler job: pre-build the morning summary for every enabled desk user, in their own permissions."""
	users = frappe.get_all("User", filters={"enabled": 1, "user_type": "System User"}, pluck="name")
	for user in users:
		if user == "Guest":
			continue
		try:
			frappe.set_user(user)
			text = _brief_text(ar=True, live=True)
			if text:
				_store_set(_BRIEF_KEY.format(u=user), text, 60 * 60 * 36)
		except Exception:
			frappe.log_error("orbit_mate daily brief failed for " + user)
		finally:
			frappe.set_user("Administrator")
	frappe.db.commit()


@frappe.whitelist()
def brief(lang=None):
	"""The chat widget calls this on open: today's summary, shown once per day per user."""
	if frappe.session.user == "Guest":
		return {"show": False}
	ar = (lang or "ar").startswith("ar")
	day = nowdate()
	if _store_get(_BRIEF_SHOWN.format(u=frappe.session.user, d=day)):
		return {"show": False}
	text = _brief_text(ar)
	if not text:
		return {"show": False}
	_store_set(_BRIEF_SHOWN.format(u=frappe.session.user, d=day), "1", 60 * 60 * 30)
	return {"show": True, "answer": text}
