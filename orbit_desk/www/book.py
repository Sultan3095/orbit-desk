import frappe


def get_context(context):
	context.no_cache = 1
	context.services = frappe.get_all("Orbit Service", filters={"disabled": 0},
		fields=["name", "service_name", "duration_minutes", "description"], order_by="service_name asc")
	context.title = "حجز موعد"
