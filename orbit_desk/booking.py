"""Item 40: appointment booking. The only guest-facing endpoints in the app.
Slots are computed server side; booking always lands as Pending for staff to confirm.
Nothing is emailed or messaged from here."""
import re

import frappe
from frappe import _
from frappe.utils import add_to_date, get_datetime, getdate, now_datetime, today

PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,20}$")
MAX_DAYS_AHEAD = 90


def _service(name):
	if not name or not frappe.db.exists("Orbit Service", name):
		frappe.throw(_("Unknown service"))
	svc = frappe.get_doc("Orbit Service", name)
	if svc.disabled:
		frappe.throw(_("This service is not available"))
	return svc


def _day(date):
	day = getdate(date)
	if str(day) < today():
		frappe.throw(_("Pick a day in the future"))
	if (day - getdate(today())).days > MAX_DAYS_AHEAD:
		frappe.throw(_("Too far ahead"))
	return day


def _taken(service, day):
	rows = frappe.get_all("Orbit Appointment",
		filters={"service": service.name, "appointment_date": day, "status": ["!=", "Cancelled"]},
		pluck="start_time")
	return {str(r)[:5] for r in rows}


def _td(value, default):
	import datetime
	if hasattr(value, "total_seconds"):
		return value
	try:
		parts = str(value).split(":")
		return datetime.timedelta(hours=int(parts[0]), minutes=int(parts[1]) if len(parts) > 1 else 0, seconds=int(parts[2]) if len(parts) > 2 else 0)
	except Exception:
		return default


def _slots(service, day):
	import datetime
	base = get_datetime(str(day))
	start = base + _td(service.open_time, datetime.timedelta(hours=9))
	end = base + _td(service.close_time, datetime.timedelta(hours=17))
	step = int(service.slot_minutes or 30)
	dur = int(service.duration_minutes or 30)
	taken = _taken(service, day)
	out = []
	while add_to_date(start, minutes=dur) <= end:
		label = str(start.time())[:5]
		out.append({"time": label, "free": label not in taken and start > now_datetime()})
		start = add_to_date(start, minutes=step)
	return out


@frappe.whitelist(allow_guest=True)
def get_services():
	return frappe.get_all("Orbit Service", filters={"disabled": 0},
		fields=["name", "service_name", "duration_minutes", "description"], order_by="service_name asc")


@frappe.whitelist(allow_guest=True)
def get_slots(service, date):
	svc = _service(service)
	return {"slots": _slots(svc, _day(date))}


@frappe.whitelist(allow_guest=True)
def book(service, date, time, customer_name, phone, notes=None, website=None):
	if website:  # honeypot: bots fill it, people never see it
		return {"ok": True}
	svc = _service(service)
	day = _day(date)
	customer_name = (customer_name or "").strip()
	phone = (phone or "").strip()
	if len(customer_name) < 2:
		frappe.throw(_("We need your name"))
	if not PHONE_RE.match(phone):
		frappe.throw(_("Check the phone number"))
	slot = str(time or "")[:5]
	if slot not in [s["time"] for s in _slots(svc, day) if s["free"]]:
		frappe.throw(_("That time is taken, pick another"))
	doc = frappe.get_doc({
		"doctype": "Orbit Appointment", "customer_name": customer_name[:140], "phone": phone,
		"service": svc.name, "appointment_date": str(day), "start_time": slot,
		"status": "Pending", "notes": (notes or "")[:1000],
	})
	doc.insert(ignore_permissions=True)
	return {"ok": True, "name": doc.name, "date": str(day), "time": slot}
