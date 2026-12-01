"""Seed the chatbot's small-talk replies once. Safe to re-run: existing triggers are kept,
so any edits the user made survive later migrations."""
import frappe

REPLIES = [
	("صباح الخير", "صباح النور! أقدر أساعدك في إيه النهارده؟"),
	("مساء الخير", "مساء النور! تحب تسأل عن إيه؟"),
	("ازيك", "تمام الحمد لله! اسألني عن أي حاجة في ERPNext."),
	("عامل ايه", "الحمد لله تمام! أقدر أساعدك في إيه؟"),
	("اخبارك", "الحمد لله! اسألني عن أي حاجة في النظام."),
	("اهلا", "أهلاً بيك! اسأل عن أي حاجة في ERPNext."),
	("اهلا وسهلا", "أهلاً وسهلاً! أقدر أساعدك في إيه؟"),
	("شكرا", "العفو! لو احتجت أي حاجة تانية أنا موجود."),
	("مع السلامة", "مع السلامة! أنا موجود لما تحتاجني."),
	("hello", "Hello! Ask me anything about ERPNext."),
	("hi", "Hi there! How can I help?"),
	("hey", "Hey! What can I do for you?"),
	("good morning", "Good morning! How can I help you today?"),
	("good evening", "Good evening! What can I help you with?"),
	("thanks", "You're welcome! Ask me anything else anytime."),
	("thank you", "You're welcome! Happy to help."),
	("bye", "Bye! I'll be here when you need me."),
]


def execute():
	if not frappe.db.exists("DocType", "Orbit Chat Reply"):
		return
	for trigger, response in REPLIES:
		if not frappe.db.exists("Orbit Chat Reply", {"trigger": trigger}):
			frappe.get_doc({
				"doctype": "Orbit Chat Reply",
				"trigger": trigger,
				"response": response,
			}).insert(ignore_permissions=True)
