import unittest

import frappe

from orbit_desk import chat, work

COMPANY = "Orbit Test Co"


def ensure_company():
	if frappe.db.exists("Company", COMPANY):
		return COMPANY
	# raw test sites lack the setup-wizard fixture Company.on_update expects
	if not frappe.db.exists("Warehouse Type", "Transit"):
		frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(ignore_permissions=True)
	co = frappe.get_doc({"doctype": "Company", "company_name": COMPANY, "abbr": "OTC",
		"default_currency": "EGP", "country": "Egypt"})
	co.insert(ignore_permissions=True)
	def acct(atype):
		return frappe.db.get_value("Account", {"company": COMPANY, "account_type": atype}, "name")
	updates = {
		"default_receivable_account": acct("Receivable"),
		"default_payable_account": acct("Payable"),
		"default_cash_account": acct("Cash") or acct("Bank"),
		"default_income_account": acct("Income Account"),
		"cost_center": frappe.db.get_value("Cost Center", {"company": COMPANY, "is_group": 1}, "name"),
	}
	frappe.db.set_value("Company", COMPANY, {k: v for k, v in updates.items() if v})
	frappe.db.commit()
	return COMPANY


def ensure_root(doctype, name):
	"""Raw test sites lack setup-wizard fixtures; create the root node when missing."""
	if not frappe.db.exists(doctype, name):
		field = {"Item Group": "item_group_name", "Customer Group": "customer_group_name",
			"Territory": "territory_name", "Supplier Group": "supplier_group_name", "UOM": "uom_name"}[doctype]
		doc = {"doctype": doctype, field: name}
		if doctype != "UOM":
			doc["is_group"] = 1
		frappe.get_doc(doc).insert(ignore_permissions=True)


def ensure_party_types():
	for pt, typ in (("Customer", "Receivable"), ("Supplier", "Payable")):
		if not frappe.db.exists("Party Type", pt):
			frappe.get_doc({"doctype": "Party Type", "party_type": pt, "account_type": typ}).insert(ignore_permissions=True)


def ensure_fiscal_year():
	from frappe.utils import nowdate, getdate
	today = getdate(nowdate())
	if frappe.db.sql("select name from `tabFiscal Year` where disabled=0 and %s between year_start_date and year_end_date", today):
		return
	name = "Orbit Test FY %s" % today.year
	if not frappe.db.exists("Fiscal Year", name):
		frappe.get_doc({"doctype": "Fiscal Year", "year": name, "year_start_date": "%s-01-01" % today.year,
			"year_end_date": "%s-12-31" % today.year}).insert(ignore_permissions=True)


def ensure_price_list():
	if not frappe.db.get_value("Price List", {"selling": 1, "enabled": 1}, "name"):
		cur = frappe.db.get_value("Company", COMPANY, "default_currency") or "EGP"
		frappe.get_doc({"doctype": "Price List", "price_list_name": "Orbit Test Selling", "currency": cur,
			"selling": 1, "enabled": 1}).insert(ignore_permissions=True)


def ensure_item(code="Orbit Test Item"):
	ensure_price_list()
	ensure_fiscal_year()
	if frappe.db.exists("Item", code):
		return code
	ensure_root("Item Group", "All Item Groups")
	ensure_root("UOM", "Nos")
	frappe.get_doc({"doctype": "Item", "item_code": code, "item_name": code,
		"item_group": "All Item Groups",
		"stock_uom": "Nos", "is_stock_item": 0}).insert(ignore_permissions=True)
	frappe.db.commit()
	return code


def ensure_customer(name="عميل تجربة أوربت"):
	ensure_party_types()
	ensure_root("Customer Group", "All Customer Groups")
	ensure_root("Territory", "All Territories")
	if frappe.db.exists("Customer", {"customer_name": name}):
		return frappe.db.get_value("Customer", {"customer_name": name}, "name")
	return work._create_party("Customer", name).name


def ensure_supplier(name="مورد تجربة أوربت"):
	ensure_root("Supplier Group", "All Supplier Groups")
	if frappe.db.exists("Supplier", {"supplier_name": name}):
		return frappe.db.get_value("Supplier", {"supplier_name": name}, "name")
	return work._create_party("Supplier", name).name


class TestChatTxn(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		frappe.set_user("Administrator")
		ensure_company()
		ensure_item()
		cls.customer = ensure_customer()
		cls.supplier = ensure_supplier()
		frappe.db.commit()

	def setUp(self):
		frappe.set_user("Administrator")
		work._store_del(work._PENDING_KEY.format(u="Administrator"))
		self._docs = []

	def tearDown(self):
		frappe.set_user("Administrator")
		work._store_del(work._PENDING_KEY.format(u="Administrator"))
		for doctype, name in self._docs:
			try:
				frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)
			except Exception:
				pass
		frappe.db.commit()

	def test_sales_invoice_full_sentence(self):
		r = chat.ask("اعمل فاتورة مبيعات لعميل تجربة أوربت: Orbit Test Item 2×100", lang="ar")
		self.assertTrue(r["confirm"])
		self.assertIn("الإجمالي: 200", r["answer"])
		self.assertEqual(0, frappe.db.count("Sales Invoice", {"customer": self.customer}))
		r = chat.ask("أيوه", lang="ar")
		self.assertTrue(r.get("action_done"), r.get("answer"))
		name = frappe.db.get_value("Sales Invoice", {"customer": self.customer}, "name")
		self.assertTrue(name)
		self._docs.append(("Sales Invoice", name))
		doc = frappe.get_doc("Sales Invoice", name)
		self.assertEqual(0, doc.docstatus)  # draft, never submitted
		self.assertEqual("Administrator", doc.owner)
		self.assertEqual(2, doc.items[0].qty)
		self.assertEqual(100, doc.items[0].rate)

	def test_asks_for_missing_party_then_creates_it(self):
		r = chat.ask("اعمل عرض سعر: Orbit Test Item 1×50", lang="ar")
		self.assertIn("لمين", r["answer"])
		r = chat.ask("شركة عرض أسعار تجريبية", lang="ar")  # party does not exist yet
		self.assertIn("مش موجود", r["answer"])
		r = chat.ask("أيوه", lang="ar")  # create the customer
		self.assertIn("الإجمالي: 50", r["answer"])
		r = chat.ask("نعم", lang="ar")
		self.assertTrue(r.get("action_done"), r.get("answer"))
		name = frappe.db.get_value("Quotation", {"party_name": "شركة عرض أسعار تجريبية"}, "name")
		self.assertTrue(name)
		self._docs.append(("Quotation", name))
		self._docs.append(("Customer", "شركة عرض أسعار تجريبية"))

	def test_asks_for_missing_qty(self):
		r = chat.ask("اعمل طلب بيع لعميل تجربة أوربت: Orbit Test Item سعر 75", lang="ar")
		self.assertIn("كام قطعة", r["answer"])
		r = chat.ask("4", lang="ar")
		self.assertIn("4 × 75 = 300", r["answer"])
		r = chat.ask("أيوه", lang="ar")
		self.assertTrue(r.get("action_done"), r.get("answer"))
		name = frappe.db.get_value("Sales Order", {"customer": self.customer}, "name")
		self._docs.append(("Sales Order", name))

	def test_unknown_item_offers_create_and_no_cancels(self):
		r = chat.ask("اعمل فاتورة مبيعات لعميل تجربة أوربت: صنف مسطرة وهمية 1×10", lang="ar")
		self.assertIn("مش موجود", r["answer"])
		r = chat.ask("لا", lang="ar")
		self.assertIn("مفيش حاجة", r["answer"])
		self.assertFalse(frappe.db.exists("Item", "مسطرة وهمية"))

	def test_unknown_item_created_on_yes(self):
		r = chat.ask("اعمل فاتورة مبيعات لعميل تجربة أوربت: صنف مسطرة حديد 3×20", lang="ar")
		self.assertIn("أعمله صنف جديد؟", r["answer"])
		r = chat.ask("أيوه", lang="ar")
		self.assertIn("الإجمالي: 60", r["answer"])
		r = chat.ask("أيوه", lang="ar")
		self.assertTrue(r.get("action_done"), r.get("answer"))
		self.assertTrue(frappe.db.exists("Item", "مسطرة حديد"))
		name = frappe.db.get_value("Sales Invoice", {"customer": self.customer}, "name")
		self._docs.append(("Sales Invoice", name))
		self._docs.append(("Item", "مسطرة حديد"))

	def test_purchase_order(self):
		r = chat.ask("اعمل طلب شراء لمورد تجربة أوربت: Orbit Test Item 5×30", lang="ar")
		self.assertIn("الإجمالي: 150", r["answer"])
		r = chat.ask("أيوه", lang="ar")
		self.assertTrue(r.get("action_done"), r.get("answer"))
		name = frappe.db.get_value("Purchase Order", {"supplier": self.supplier}, "name")
		self.assertTrue(name)
		self._docs.append(("Purchase Order", name))
		self.assertEqual(0, frappe.get_doc("Purchase Order", name).docstatus)

	def test_payment_entry_receive(self):
		frappe.defaults.set_user_default("Company", COMPANY, "Administrator")
		r = chat.ask("سجل سند قبض من عميل تجربة أوربت مبلغ 500", lang="ar")
		self.assertIn("500", r["answer"])
		r = chat.ask("أيوه", lang="ar")
		self.assertTrue(r.get("action_done"), r.get("answer"))
		name = frappe.db.get_value("Payment Entry", {"party": self.customer}, "name")
		self.assertTrue(name)
		self._docs.append(("Payment Entry", name))
		doc = frappe.get_doc("Payment Entry", name)
		self.assertEqual(0, doc.docstatus)
		self.assertEqual("Receive", doc.payment_type)
		self.assertEqual(500, doc.paid_amount)

	def test_cancel_midway_creates_nothing(self):
		chat.ask("اعمل فاتورة مبيعات لعميل تجربة أوربت: Orbit Test Item 1×10", lang="ar")
		r = chat.ask("الغاء", lang="ar")
		self.assertIn("مفيش حاجة", r["answer"])
		self.assertEqual(0, frappe.db.count("Sales Invoice", {"customer": self.customer}))

	def test_quotation_english_flow(self):
		r = chat.ask("create quotation for عميل تجربة أوربت: Orbit Test Item 2x10", lang="en")
		self.assertTrue(r["confirm"])
		self.assertIn("Total: 20", r["answer"])
		r = chat.ask("yes", lang="en")
		self.assertTrue(r.get("action_done"), r.get("answer"))
		name = frappe.db.get_value("Quotation", {"party_name": self.customer}, "name")
		self._docs.append(("Quotation", name))
