"""Seed demo data for the screenshot run (CI only)."""
import frappe


def run():
	frappe.set_user("Administrator")
	frappe.db.set_single_value("System Settings", "setup_complete", 1)
	for wt in ("Transit",):
		if frappe.db.exists("DocType", "Warehouse Type") and not frappe.db.exists("Warehouse Type", wt):
			frappe.get_doc({"doctype": "Warehouse Type", "name": wt}).insert(ignore_permissions=True)
	if not frappe.db.exists("Company", "Orbit Trading Co."):
		frappe.get_doc({"doctype": "Company", "company_name": "Orbit Trading Co.", "abbr": "OTC", "default_currency": "EGP", "country": "Egypt"}).insert()
	statuses = ["Open"] * 7 + ["Replied"] * 3 + ["Converted"] * 5 + ["Lost Quotation"] * 2
	for i, st in enumerate(statuses):
		frappe.get_doc({"doctype": "Lead", "first_name": f"Lead{i}", "status": st}).insert(ignore_if_duplicate=True)
	for i in range(8):
		if not frappe.db.exists("Customer", f"Customer {i}"):
			frappe.get_doc({"doctype": "Customer", "customer_name": f"Customer {i}", "customer_type": "Company"}).insert()
	if frappe.db.exists("DocType", "Employee"):
		for dt, name in (("Designation", "Senior Accountant"), ("Department", "Finance")):
			if not frappe.db.exists(dt, name) and not frappe.db.exists(dt, name + " - OTC"):
				doc = frappe.get_doc({"doctype": dt, ("designation_name" if dt == "Designation" else "department_name"): name})
				if dt == "Department":
					doc.company = "Orbit Trading Co."
				doc.insert()
		from PIL import Image, ImageDraw
		img = Image.new("RGB", (400, 400), "#cbd5e1"); d = ImageDraw.Draw(img)
		d.ellipse((140, 80, 260, 200), fill="#64748b"); d.ellipse((60, 230, 340, 520), fill="#64748b")
		import io
		buf = io.BytesIO(); img.save(buf, "PNG")
		f = frappe.get_doc({"doctype": "File", "file_name": "ahmed.png", "content": buf.getvalue(), "is_private": 0}).insert()
		dept = frappe.db.get_value("Department", {"department_name": "Finance"}, "name")
		emp = frappe.get_doc({"doctype": "Employee", "first_name": "Ahmed", "last_name": "El-Sayed", "gender": "Male", "date_of_birth": "1992-05-10",
			"date_of_joining": "2021-03-14", "company": "Orbit Trading Co.", "status": "Active", "designation": "Senior Accountant", "department": dept,
			"cell_number": "+20 100 123 4567", "company_email": "ahmed@orbit.example", "image": f.file_url, "employment_type": None}).insert()
		frappe.db.set_value("Employee", emp.name, "image", f.file_url)
		print("EMPLOYEE", emp.name)
	frappe.db.commit()
