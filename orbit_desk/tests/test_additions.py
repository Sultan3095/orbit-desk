import json
import unittest

import frappe

from orbit_desk import additions


def make_user(email, first="Od"):
	if not frappe.db.exists("User", email):
		frappe.get_doc({"doctype": "User", "email": email, "first_name": first, "send_welcome_email": 0}).insert(ignore_permissions=True)


class TestSearchPalette(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_finds_doctype(self):
		r = additions.search_anything("user")
		self.assertIn("User", r["doctypes"])

	def test_finds_document_by_title(self):
		make_user("test_od_search@example.com", "Zebraquest")
		frappe.db.commit()
		r = additions.search_anything("Zebraquest")
		self.assertTrue(any(d["doctype"] == "User" and d["name"] == "test_od_search@example.com" for d in r["documents"]))

	def test_empty_and_guest(self):
		self.assertEqual(additions.search_anything(""), {"workspaces": [], "doctypes": [], "documents": []})
		frappe.set_user("Guest")
		try:
			self.assertEqual(additions.search_anything("user")["doctypes"], [])
		finally:
			frappe.set_user("Administrator")

	def test_respects_permissions(self):
		make_user("test_od_noperms@example.com")
		frappe.db.commit()
		frappe.set_user("test_od_noperms@example.com")
		try:
			r = additions.search_anything("doctype")
			self.assertNotIn("DocType", r["doctypes"])
			self.assertTrue(all(d["doctype"] != "DocType" for d in r["documents"]))
		finally:
			frappe.set_user("Administrator")


class TestTodayBoard(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		additions.set_today_pins([])

	def test_board_shape_and_todo(self):
		td = frappe.get_doc({"doctype": "ToDo", "description": "od today test", "allocated_to": "Administrator", "reference_type": "User", "reference_name": "Administrator"}).insert(ignore_permissions=True)
		b = additions.today_board()
		self.assertTrue(b["name"])
		self.assertGreaterEqual(b["todos_open"], 1)
		self.assertTrue(any(t["name"] == td.name for t in b["todos"]))
		frappe.delete_doc("ToDo", td.name, ignore_permissions=True)

	def test_pins_roundtrip(self):
		additions.set_today_pins(["user", "to-do", "user"])
		self.assertEqual(additions._pins(), ["User", "ToDo"])
		b = additions.today_board()
		self.assertEqual([c["doctype"] for c in b["cards"]], ["User", "ToDo"])

	def test_guest_denied(self):
		frappe.set_user("Guest")
		try:
			self.assertRaises(frappe.PermissionError, additions.today_board)
		finally:
			frappe.set_user("Administrator")


class TestChatter(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_post_and_list(self):
		td = frappe.get_doc({"doctype": "ToDo", "description": "od chatter test"}).insert(ignore_permissions=True)
		additions.chatter_post("ToDo", td.name, "hello <b>world</b>\nline2")
		r = additions.chatter_list("ToDo", td.name)
		self.assertEqual(len(r["comments"]), 1)
		self.assertIn("line2", r["comments"][0]["text"])
		self.assertNotIn("<b>world</b>", r["comments"][0]["text"])
		frappe.delete_doc("ToDo", td.name, ignore_permissions=True)

	def test_guest_denied(self):
		frappe.set_user("Guest")
		try:
			self.assertRaises(frappe.PermissionError, additions.chatter_list, "ToDo", "x")
			self.assertRaises(frappe.PermissionError, additions.chatter_post, "ToDo", "x", "hi")
		finally:
			frappe.set_user("Administrator")


class TestBoard(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_columns_for_todo(self):
		td = frappe.get_doc({"doctype": "ToDo", "description": "od board test"}).insert(ignore_permissions=True)
		r = additions.board_columns("ToDo")
		self.assertEqual(r["doctype"], "ToDo")
		self.assertIn("Open", r["options"])
		open_col = [c for c in r["columns"] if c["status"] == "Open"][0]
		self.assertTrue(any(c["name"] == td.name for c in open_col["cards"]))
		self.assertTrue(r["can_write"])
		frappe.delete_doc("ToDo", td.name, ignore_permissions=True)

	def test_move_changes_status(self):
		td = frappe.get_doc({"doctype": "ToDo", "description": "od board move"}).insert(ignore_permissions=True)
		r = additions.board_move("ToDo", td.name, "Closed")
		self.assertEqual(r["status"], "Closed")
		self.assertEqual(frappe.db.get_value("ToDo", td.name, "status"), "Closed")
		frappe.delete_doc("ToDo", td.name, ignore_permissions=True)

	def test_move_rejects_bad_status(self):
		td = frappe.get_doc({"doctype": "ToDo", "description": "od board bad"}).insert(ignore_permissions=True)
		self.assertRaises(frappe.ValidationError, additions.board_move, "ToDo", td.name, "Flying")
		frappe.delete_doc("ToDo", td.name, ignore_permissions=True)

	def test_no_status_field_rejected(self):
		self.assertRaises(frappe.ValidationError, additions.board_columns, "Comment")

	def test_move_denied_without_write(self):
		make_user("test_od_board@example.com")
		frappe.db.commit()
		frappe.set_user("test_od_board@example.com")
		try:
			self.assertRaises(frappe.PermissionError, additions.board_move, "User", "Administrator", "Active")
		finally:
			frappe.set_user("Administrator")


def make_workflow():
	name = "od test wf"
	for st in ("Open", "Done"):
		if not frappe.db.exists("Workflow State", st):
			frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": st}).insert(ignore_permissions=True)
	if not frappe.db.exists("Workflow Action Master", "Finish"):
		frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": "Finish"}).insert(ignore_permissions=True)
	if frappe.db.exists("Workflow", name):
		frappe.delete_doc("Workflow", name, ignore_permissions=True)
		frappe.db.commit()
	frappe.get_doc({
		"doctype": "Workflow", "workflow_name": name, "document_type": "ToDo", "is_active": 1,
		"states": [
			{"state": "Open", "doc_status": "0", "allow_edit": "All"},
			{"state": "Done", "doc_status": "0", "allow_edit": "All"},
		],
		"transitions": [
			{"state": "Open", "action": "Finish", "next_state": "Done", "allowed": "All"},
		],
	}).insert(ignore_permissions=True)
	frappe.clear_cache(doctype="ToDo")
	return name


class TestApprovals(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		if frappe.db.exists("Workflow", "od test wf"):
			frappe.db.set_value("Workflow", "od test wf", "is_active", 0)
			frappe.clear_cache(doctype="ToDo")

	def test_plain_assignment_close(self):
		doc = frappe.get_doc({"doctype": "ToDo", "description": "od appr plain doc"}).insert(ignore_permissions=True)
		td = frappe.get_doc({"doctype": "ToDo", "description": "od appr plain", "allocated_to": "Administrator", "reference_type": "ToDo", "reference_name": doc.name}).insert(ignore_permissions=True)
		r = additions.approvals_list()
		item = [i for i in r["items"] if i["todo"] == td.name]
		self.assertTrue(item)
		self.assertEqual(item[0]["actions"], [])
		out = additions.approvals_decide(td.name)
		self.assertEqual(out["state"], "Done")
		self.assertEqual(frappe.db.get_value("ToDo", td.name, "status"), "Closed")
		frappe.delete_doc("ToDo", td.name, ignore_permissions=True)
		frappe.delete_doc("ToDo", doc.name, ignore_permissions=True)

	def test_workflow_approve(self):
		make_workflow()
		doc = frappe.get_doc({"doctype": "ToDo", "description": "od appr wf doc"}).insert(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value("ToDo", doc.name, "workflow_state"), "Open")
		td = frappe.get_doc({"doctype": "ToDo", "description": "od appr wf", "allocated_to": "Administrator", "reference_type": "ToDo", "reference_name": doc.name}).insert(ignore_permissions=True)
		r = additions.approvals_list()
		item = [i for i in r["items"] if i["todo"] == td.name][0]
		self.assertEqual(item["state"], "Open")
		self.assertIn("Finish", item["actions"])
		out = additions.approvals_decide(td.name, "Finish")
		self.assertEqual(out["state"], "Done")
		self.assertEqual(frappe.db.get_value("ToDo", doc.name, "workflow_state"), "Done")
		self.assertEqual(frappe.db.get_value("ToDo", td.name, "status"), "Closed")
		frappe.delete_doc("ToDo", td.name, ignore_permissions=True)
		frappe.delete_doc("ToDo", doc.name, ignore_permissions=True)

	def test_cannot_decide_for_someone_else(self):
		make_user("test_od_appr@example.com")
		doc = frappe.get_doc({"doctype": "ToDo", "description": "od appr other doc"}).insert(ignore_permissions=True)
		td = frappe.get_doc({"doctype": "ToDo", "description": "od appr other", "allocated_to": "test_od_appr@example.com", "reference_type": "ToDo", "reference_name": doc.name}).insert(ignore_permissions=True)
		frappe.db.commit()
		frappe.set_user("test_od_appr2@example.com")
		if not frappe.db.exists("User", "test_od_appr2@example.com"):
			frappe.set_user("Administrator")
			make_user("test_od_appr2@example.com")
			frappe.db.commit()
			frappe.set_user("test_od_appr2@example.com")
		try:
			self.assertRaises(frappe.PermissionError, additions.approvals_decide, td.name)
		finally:
			frappe.set_user("Administrator")
			frappe.delete_doc("ToDo", td.name, ignore_permissions=True)
			frappe.delete_doc("ToDo", doc.name, ignore_permissions=True)


class TestWorkOrders(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		make_user("test_od_tech@example.com", "Tech")
		make_user("test_od_other@example.com", "Other")
		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")

	def make_wo(self, technician="test_od_tech@example.com"):
		return frappe.get_doc({"doctype": "Orbit Work Order", "subject": "fix AC", "technician": technician, "customer": "Cust"}).insert(ignore_permissions=True)

	def test_technician_moves_own(self):
		wo = self.make_wo()
		frappe.set_user("test_od_tech@example.com")
		try:
			r = additions.work_order_set_status(wo.name, "In Progress")
			self.assertEqual(r["status"], "In Progress")
		finally:
			frappe.set_user("Administrator")
			frappe.delete_doc("Orbit Work Order", wo.name, ignore_permissions=True)

	def test_done_needs_note(self):
		wo = self.make_wo()
		frappe.set_user("test_od_tech@example.com")
		try:
			self.assertRaises(frappe.ValidationError, additions.work_order_set_status, wo.name, "Done")
			r = additions.work_order_set_status(wo.name, "Done", "replaced filter")
			self.assertEqual(r["status"], "Done")
		finally:
			frappe.set_user("Administrator")
			frappe.delete_doc("Orbit Work Order", wo.name, ignore_permissions=True)

	def test_other_user_denied_manager_ok(self):
		wo = self.make_wo()
		frappe.set_user("test_od_other@example.com")
		try:
			self.assertRaises(frappe.PermissionError, additions.work_order_set_status, wo.name, "In Progress")
		finally:
			frappe.set_user("Administrator")
		r = additions.work_order_set_status(wo.name, "Cancelled")
		self.assertEqual(r["status"], "Cancelled")
		frappe.delete_doc("Orbit Work Order", wo.name, ignore_permissions=True)


class TestBooking(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		if not frappe.db.exists("Orbit Service", "TestCut"):
			frappe.get_doc({"doctype": "Orbit Service", "service_name": "TestCut", "duration_minutes": 30, "slot_minutes": 30, "open_time": "09:00:00", "close_time": "12:00:00"}).insert(ignore_permissions=True)
		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")

	def future(self, days=3):
		return str(frappe.utils.add_days(frappe.utils.today(), days))

	def test_services_listed_for_guest(self):
		from orbit_desk import booking
		frappe.set_user("Guest")
		try:
			services = booking.get_services()
			self.assertTrue(any(s["name"] == "TestCut" for s in services))
		finally:
			frappe.set_user("Administrator")

	def test_slots_and_double_booking(self):
		from orbit_desk import booking
		day = self.future()
		slots = booking.get_slots("TestCut", day)["slots"]
		self.assertTrue(slots)
		self.assertTrue(all(s["free"] for s in slots))
		first = slots[0]["time"]
		r = booking.book("TestCut", day, first, "Ahmed Test", "01001234567")
		self.assertTrue(r["ok"])
		slots2 = booking.get_slots("TestCut", day)["slots"]
		self.assertFalse([s for s in slots2 if s["time"] == first][0]["free"])
		self.assertRaises(frappe.ValidationError, booking.book, "TestCut", day, first, "Other Person", "01007654321")
		frappe.delete_doc("Orbit Appointment", r["name"], ignore_permissions=True)

	def test_booking_validation(self):
		from orbit_desk import booking
		self.assertRaises(frappe.ValidationError, booking.book, "TestCut", "2020-01-01", "09:00", "Ahmed Test", "01001234567")
		self.assertRaises(frappe.ValidationError, booking.book, "TestCut", self.future(), "09:00", "A", "01001234567")
		self.assertRaises(frappe.ValidationError, booking.book, "TestCut", self.future(), "09:00", "Ahmed Test", "abc")
		self.assertRaises(frappe.ValidationError, booking.book, "NoSuchService", self.future(), "09:00", "Ahmed Test", "01001234567")
		# honeypot returns ok without creating anything
		before = frappe.db.count("Orbit Appointment")
		r = booking.book("TestCut", self.future(), "09:00", "Bot", "01001234567", website="http://spam")
		self.assertTrue(r["ok"])
		self.assertEqual(frappe.db.count("Orbit Appointment"), before)

	def test_cancel_frees_slot(self):
		from orbit_desk import booking
		day = self.future(4)
		r = booking.book("TestCut", day, "10:00", "Ahmed Test", "01001234567")
		frappe.db.set_value("Orbit Appointment", r["name"], "status", "Cancelled")
		slots = booking.get_slots("TestCut", day)["slots"]
		self.assertTrue([s for s in slots if s["time"] == "10:00"][0]["free"])
		frappe.delete_doc("Orbit Appointment", r["name"], ignore_permissions=True)


class TestCampaign(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def make_campaign(self):
		return frappe.get_doc({
			"doctype": "Orbit Campaign", "title": "od camp test", "channel": "Email", "subject": "Hi {name}",
			"message": "Hello {name} from {company}", "segment": "Manual",
			"recipients": [
				{"identifier": "a@example.com", "display_name": "Ahmed"},
				{"identifier": "b@example.com", "display_name": "Basma"},
				{"identifier": "a@example.com", "display_name": "Ahmed"},
			],
		}).insert(ignore_permissions=True)

	def test_preview_renders_and_dedupes(self):
		from orbit_desk import campaign
		doc = self.make_campaign()
		r = campaign.campaign_preview(doc.name)
		self.assertEqual(r["count"], 2)
		self.assertIn("Hello Ahmed", r["sample"][0]["message"])
		frappe.delete_doc("Orbit Campaign", doc.name, ignore_permissions=True)

	def test_simulate_logs_and_sends_nothing(self):
		from orbit_desk import campaign
		doc = self.make_campaign()
		before = frappe.db.count("Email Queue")
		r = campaign.campaign_simulate(doc.name)
		self.assertEqual(r["simulated"], 2)
		doc.reload()
		self.assertEqual(doc.total_simulated, 2)
		self.assertEqual(len(doc.simulate_log), 2)
		self.assertIn("Hello Basma", doc.simulate_log[1].preview)
		self.assertEqual(frappe.db.count("Email Queue"), before)
		frappe.delete_doc("Orbit Campaign", doc.name, ignore_permissions=True)

	def test_segment_all_contacts(self):
		from orbit_desk import campaign
		c = frappe.get_doc({"doctype": "Contact", "first_name": "Odcontact"}).insert(ignore_permissions=True)
		c.append("email_ids", {"email_id": "odcontact@example.com", "is_primary": 1})
		c.save(ignore_permissions=True)
		doc = frappe.get_doc({"doctype": "Orbit Campaign", "title": "od camp seg", "channel": "Email", "message": "Hi {name}", "segment": "All Contacts"}).insert(ignore_permissions=True)
		r = campaign.campaign_preview(doc.name)
		self.assertTrue(any(s["to"] == "odcontact@example.com" for s in r["sample"] + [{"to": x} for x in []]) or r["count"] >= 1)
		ids = [s["to"] for s in r["sample"]]
		full = campaign._resolve_recipients(doc)
		self.assertIn("odcontact@example.com", [x["id"] for x in full])
		frappe.delete_doc("Orbit Campaign", doc.name, ignore_permissions=True)
		frappe.delete_doc("Contact", c.name, ignore_permissions=True)

	def test_guest_denied(self):
		from orbit_desk import campaign
		frappe.set_user("Guest")
		try:
			self.assertRaises(frappe.PermissionError, campaign.campaign_preview, "x")
		finally:
			frappe.set_user("Administrator")


class TestScan(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def test_lookup_guard_and_unknown(self):
		from orbit_desk import scan
		if not frappe.db.exists("DocType", "Item"):
			self.assertRaises(frappe.ValidationError, scan.scan_lookup, "x")
		else:
			self.assertFalse(scan.scan_lookup("no-such-barcode-xyz-od")["ok"])

	def test_count_guard_and_warehouse_check(self):
		from orbit_desk import scan
		if not frappe.db.exists("DocType", "Stock Reconciliation"):
			self.assertRaises(frappe.ValidationError, scan.count_create, "x", "[]")
		else:
			self.assertRaises(frappe.ValidationError, scan.count_create, "no-such-warehouse-xyz", json.dumps([{"barcode": "x", "qty": 1}]))
			self.assertRaises(frappe.ValidationError, scan.count_create, None, "[]")

	def test_full_flow_when_masters_exist(self):
		if not (frappe.db.exists("DocType", "Item") and frappe.db.exists("UOM", "Nos")):
			self.skipTest("ERPNext masters not set up on this site")
		from orbit_desk import scan
		company = frappe.db.get_value("Company", {}, "name")
		if not company:
			self.skipTest("no company on this site")
		if not frappe.db.exists("Item Group", "OD Group"):
			frappe.get_doc({"doctype": "Item Group", "item_group_name": "OD Group", "is_group": 0, "parent_item_group": "All Item Groups"}).insert(ignore_permissions=True)
		if not frappe.db.exists("Item", "OD-SCAN-1"):
			frappe.get_doc({"doctype": "Item", "item_code": "OD-SCAN-1", "item_name": "Scan Test Item", "item_group": "OD Group", "stock_uom": "Nos", "is_stock_item": 1,
				"barcodes": [{"barcode": "OD-BARCODE-1"}]}).insert(ignore_permissions=True)
		if not frappe.db.exists("Warehouse", "OD Stores - OT"):
			root = frappe.db.get_value("Warehouse", {"is_group": 1, "company": company}, "name")
			if not root:
				self.skipTest("no root warehouse")
			frappe.get_doc({"doctype": "Warehouse", "warehouse_name": "OD Stores", "company": company, "parent_warehouse": root, "is_group": 0}).insert(ignore_permissions=True)
		frappe.db.commit()
		r = scan.scan_lookup("OD-BARCODE-1")
		self.assertTrue(r["ok"])
		self.assertEqual(r["item_code"], "OD-SCAN-1")
		wh = frappe.db.get_value("Warehouse", {"company": company, "is_group": 0}, "name")
		try:
			out = scan.count_create(wh, json.dumps([{"barcode": "OD-BARCODE-1", "qty": 7}]))
		except Exception as e:
			if "Difference Account" in str(e):
				self.skipTest("raw test company has no Asset/Liability opening account (v16 chart of accounts)")
			raise
		sr = frappe.get_doc("Stock Reconciliation", out["name"])
		self.assertEqual(sr.docstatus, 0)
		self.assertEqual(sr.items[0].qty, 7)
		frappe.delete_doc("Stock Reconciliation", out["name"], ignore_permissions=True)
