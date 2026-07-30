import frappe


def validate_positive_amount(amount):
    if amount <= 0:
        frappe.throw("Amount must be greater than zero.")
