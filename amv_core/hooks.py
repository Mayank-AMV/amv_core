app_name = "amv_core"
app_title = "AMV Core"
app_publisher = "AMV LIVING"
app_description = "Core custom application for Lantav ERP"
app_email = "amvlivingind@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "amv_core",
# 		"logo": "/assets/amv_core/logo.png",
# 		"title": "AMV Core",
# 		"route": "/amv_core",
# 		"has_permission": "amv_core.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/amv_core/css/amv_core.css"
# app_include_js = "/assets/amv_core/js/amv_core.js"

# include js, css files in header of web template
# web_include_css = "/assets/amv_core/css/amv_core.css"
# web_include_js = "/assets/amv_core/js/amv_core.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "amv_core/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# every module's scripts in a folder of its own; js/ai_approvals is shared
doctype_js = {
	"Customer": "public/js/selling/customer.js",  # 0.6.0: Approve / Reject
	"Quotation": [f"public/js/selling/{x}.js" for x in ("product_rows", "product_steps", "print_sheet", "papers", "quotation_page", "curations", "options", "versions", "preview")],  # 0.6.0: our quotation page; the tab Preview
	"Purchase Invoice": ["public/js/buying/bill_page.js", "public/js/buying/bill_form.js"],  # 0.6.0: the supplier's bill, Approve / Send back
	"AMV Stock Change": ["public/js/stock/look.js", "public/js/stock/change_form.js"],  # 0.6.0: now and after, Approve / Send back
}
_approval_lists = ["public/js/ai_approvals/keep_plain.js", "public/js/selling/approval_lists.js"]
doctype_list_js = {
	"Customer": ["public/js/selling/customer_list.js", *_approval_lists],
	"Quotation": _approval_lists,
	"Sales Order": _approval_lists,
	"Sales Invoice": _approval_lists,
	"Purchase Invoice": ["public/js/ai_approvals/keep_plain.js", "public/js/buying/approval_lists.js"],
	"AMV Stock Change": ["public/js/ai_approvals/keep_plain.js", "public/js/stock/approval_lists.js"],
}
# a module without an icon: its pages and records open inside ERPNext's own menu (Frappe's own setting)
code_only_modules = {"AMV Stock": "Stock"}

# Approvals: what waits for the owner stands in each module's own folder; amv_ai_approvals draws it
jinja = {"methods": [  # for the print layouts Lantav Quotation, Our Copy, To Be Confirmed and Estimate
	"amv_core.amv_selling.quotation_rows.amv_quotation_products",
	"amv_core.amv_selling.quotation_rows.amv_quotation_totals",
	"amv_core.amv_selling.papers.amv_own_products",
	"amv_core.amv_selling.papers.amv_brand_questions",
	"amv_core.amv_selling.versions.amv_quotation_version",
	"amv_core.amv_selling.estimate.amv_estimate_options",
	"amv_core.amv_selling.print_files.amv_picture",
	"amv_core.amv_selling.print_files.amv_print_font",
]}

amv_approval_areas = ["amv_core.amv_selling.approvals.SELLING", "amv_core.amv_buying.approvals.BUYING", "amv_core.amv_stock.approvals.STOCK"]
amv_approval_blocks = ["amv_core.amv_products.approvals.products_block"]
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "amv_core/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "amv_core.utils.jinja_methods",
# 	"filters": "amv_core.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "amv_core.install.before_install"
# after_install = "amv_core.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "amv_core.uninstall.before_uninstall"
# after_uninstall = "amv_core.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "amv_core.utils.before_app_install"
# after_app_install = "amv_core.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "amv_core.utils.before_app_uninstall"
# after_app_uninstall = "amv_core.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "amv_core.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "amv_core.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# 0.6.0: a customer made by the AI waits, switched off, until the owner approves it; a waiting customer cannot be quoted
doc_events = {
	"Customer": {
		"validate": "amv_core.amv_selling.customer.check_customer",
		"on_trash": "amv_core.amv_selling.customer.keep_from_ai",
		"before_rename": "amv_core.amv_selling.customer.keep_from_ai",
	},
	"Quotation": {
		"validate": ["amv_core.amv_selling.customer.check_quotation", "amv_core.amv_selling.quotation.check_products", "amv_core.amv_selling.quotation.check_discount", "amv_core.amv_selling.options.check_option"],
		"before_submit": "amv_core.amv_selling.options.check_submit",
		"before_update_after_submit": "amv_core.amv_selling.quotation.keep_submitted",
	},
	"Sales Order": {
		"validate": ["amv_core.amv_selling.options.check_order", "amv_core.amv_products.order_stop.check"],
	},
	"Sales Invoice": {
		"validate": "amv_core.amv_products.order_stop.check",
		"on_submit": "amv_core.amv_stock.changes.delivered",
		"on_cancel": "amv_core.amv_stock.changes.delivery_cancelled",
	},
	# 0.6.0: a product made from parts leaves Inventory with its delivery, and comes back when that is cancelled
	"Delivery Note": {
		"on_submit": "amv_core.amv_stock.changes.delivered",
		"on_cancel": "amv_core.amv_stock.changes.delivery_cancelled",
	},
	"Purchase Order": {
		"validate": "amv_core.amv_products.order_stop.check",
	},
	# 0.6.0: a supplier's bill: equal to the paper to the paisa, approved by the owner only, never submitted, cancelled or deleted by the AI
	"Purchase Invoice": {
		"before_validate": "amv_core.amv_buying.bill.prepare",
		"before_save": "amv_core.amv_buying.bill.finish",
		"before_submit": "amv_core.amv_buying.bill.check_submit",
		"on_submit": "amv_core.amv_buying.bill.confirm_hsn",
		"before_cancel": "amv_core.amv_buying.bill.keep_from_ai",
		"on_trash": "amv_core.amv_buying.bill.keep_from_ai",
		"before_rename": "amv_core.amv_buying.bill.keep_from_ai",
	},
	"Stock Entry": {
		"before_cancel": "amv_core.amv_stock.changes.keep_entry",
	},
}

# 0.6.0: the GST of a supplier's bill, line by line as printed; every other purchase invoice is ERPNext's own
extend_doctype_class = {"Purchase Invoice": "amv_core.amv_buying.bill_totals.SupplierBill"}

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# 0.5.0: every few minutes - AI roles past their end time are removed; roles ticked / unticked by hand are listed (AI roles now)
scheduler_events = {
	"all": ["amv_core.amv_ai_approvals.ai_requests.check_roles"],
}
# 0.5.0 run 2: the same check at most once a minute on use - the sandbox's scheduler is OFF (15 Apps C2)
before_request = ["amv_core.amv_ai_approvals.ai_requests.check_roles_on_request"]

# scheduler_events = {
# 	"all": [
# 		"amv_core.tasks.all"
# 	],
# 	"daily": [
# 		"amv_core.tasks.daily"
# 	],
# 	"hourly": [
# 		"amv_core.tasks.hourly"
# 	],
# 	"weekly": [
# 		"amv_core.tasks.weekly"
# 	],
# 	"monthly": [
# 		"amv_core.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "amv_core.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "amv_core.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "amv_core.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "amv_core.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["amv_core.utils.before_request"]
# after_request = ["amv_core.utils.after_request"]

# Job Events
# ----------
# before_job = ["amv_core.utils.before_job"]
# after_job = ["amv_core.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"amv_core.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

# Migration
# ---------
# 0.3.0: after every migrate - the AI Access settings page (area roles + rights) and the Approvals page (module AMV Core, shared by all modules)
# 0.6.0: + the PIM fields on Item, the price list MRP and the rights of the role PIM Feed (module AMV Products)
after_migrate = [
	"amv_core.amv_products.setup.item_fields.run",  # first: the Approvals page counts products by a field made here
	"amv_core.amv_core.setup.after_migrate.run",
]

# Fixtures
# --------
# Only the roles. Rights live in each doctype's own file (0.3.0): a "Custom DocPerm" fixture makes Frappe ignore a doctype's
# standard rights on a fresh site (it carried only 2 roles, so System Manager would have lost access).
fixtures = [
	{
		"dt": "Role",
		"filters": [
			[
				"role_name",
				"in",
				[
					"AMV Capital Manager",
					"AMV Capital Viewer",
					"AI Reader",
					"AI Requester",  # 0.5.0: may make and read AI Requests - nothing else
					"PIM Feed",  # 0.6.0: n8n's login - may bring products to AMV Products, no right on any record
					"Price Feed",  # 0.6.0: may send HSN and prices to AMV Products, where they wait for the owner; no right on any record
				],
			]
		],
	},
]