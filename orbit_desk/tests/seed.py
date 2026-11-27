"""Seed demo data for the screenshot run (CI only). Each part is independent so one failure does not stop the rest."""
import io
import traceback

import frappe


def safe(name, fn):
	try:
		fn()
		frappe.db.commit()
		print("SEED OK", name)
	except Exception:
		frappe.db.rollback()
		print("SEED FAILED", name)
		traceback.print_exc()


def mark_setup_complete():
	frappe.db.set_single_value("System Settings", "setup_complete", 1)
	frappe.db.sql("update `tabInstalled Application` set is_setup_complete = 1")
	frappe.db.sql("update `tabSingles` set value = '1' where doctype = 'System Settings' and field = 'setup_complete'")
	print("SETUP FLAG", frappe.db.get_single_value("System Settings", "setup_complete"), frappe.db.sql("select name, is_setup_complete, has_setup_wizard from `tabInstalled Application`"))
	frappe.clear_cache()


def ensure(doctype, name, **vals):
	if not frappe.db.exists(doctype, name):
		frappe.get_doc({"doctype": doctype, **vals}).insert(ignore_permissions=True)


def company():
	if frappe.db.exists("DocType", "Warehouse Type"):
		if not frappe.db.exists("Warehouse Type", "Transit"):
			frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(ignore_permissions=True)
	if not frappe.db.exists("Company", "Orbit Trading Co."):
		frappe.get_doc({"doctype": "Company", "company_name": "Orbit Trading Co.", "abbr": "OTC", "default_currency": "EGP", "country": "Egypt"}).insert()


def fiscal_year():
	if not frappe.db.exists("Fiscal Year", "2026"):
		fy = frappe.get_doc({"doctype": "Fiscal Year", "year": "2026", "year_start_date": "2026-01-01", "year_end_date": "2026-12-31"})
		fy.insert(ignore_permissions=True)


def default_company():
	frappe.db.set_single_value("Global Defaults", "default_company", "Orbit Trading Co.")
	frappe.defaults.set_user_default("company", "Orbit Trading Co.", "Administrator")
	frappe.defaults.set_global_default("company", "Orbit Trading Co.")
	frappe.db.commit()


def leads():
	statuses = ["Open"] * 7 + ["Replied"] * 3 + ["Converted"] * 5 + ["Lost Quotation"] * 2
	for i, st in enumerate(statuses):
		frappe.get_doc({"doctype": "Lead", "first_name": f"Lead{i}", "status": st}).insert(ignore_permissions=True)


def customers():
	for i in range(8):
		if not frappe.db.exists("Customer", f"Customer {i}"):
			frappe.get_doc({"doctype": "Customer", "customer_name": f"Customer {i}", "customer_type": "Company"}).insert(ignore_permissions=True)


def employee():
	if not frappe.db.exists("DocType", "Employee"):
		print("no Employee doctype")
		return
	from PIL import Image, ImageDraw

	ensure("Gender", "Male", gender="Male")
	ensure("Designation", "Senior Accountant", designation_name="Senior Accountant")
	img = Image.new("RGB", (400, 400), "#cbd5e1")
	d = ImageDraw.Draw(img)
	d.ellipse((140, 80, 260, 200), fill="#64748b")
	d.ellipse((60, 230, 340, 520), fill="#64748b")
	buf = io.BytesIO()
	img.save(buf, "PNG")
	f = frappe.get_doc({"doctype": "File", "file_name": "ahmed.png", "content": buf.getvalue(), "is_private": 0}).insert(ignore_permissions=True)
	dept = frappe.db.get_value("Department", {"company": "Orbit Trading Co."}, "name")
	emp = frappe.get_doc({"doctype": "Employee", "first_name": "Ahmed", "last_name": "El-Sayed", "gender": "Male", "date_of_birth": "1992-05-10",
		"date_of_joining": "2021-03-14", "company": "Orbit Trading Co.", "status": "Active", "designation": "Senior Accountant", "department": dept,
		"cell_number": "+20 100 123 4567", "company_email": "ahmed@orbit.example", "image": f.file_url}).insert(ignore_permissions=True)
	frappe.db.set_value("Employee", emp.name, "image", f.file_url)
	print("EMPLOYEE", emp.name)


def run():
	frappe.set_user("Administrator")
	safe("setup_complete", mark_setup_complete)
	safe("company", company)
	safe("fiscal_year", fiscal_year)
	safe("default_company", default_company)
	safe("leads", leads)
	safe("customers", customers)
	safe("employee", employee)
	safe("setup_complete_final", mark_setup_complete)
