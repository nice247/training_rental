# Training Rental

A custom Odoo 19 Community module for managing equipment rentals, built as a training project.
It includes a full rental workflow, a customer smart button, an Arabic translation and a simple JSON API.

## Features

- **Equipment** (`rental.equipment`): name, unique code, daily rate (must be > 0), status
  (available / rented / reserved / maintenance), active flag, tags, chatter and activities
- **Equipment tags** (`equipment.tag`): name and color
- **Rental orders** (`rental.order`): automatic sequence reference, customer, order date,
  order lines, computed total price, chatter and activities
- **Order lines** (`rental.order.line`): equipment, quantity, rental days, daily rate and computed amount
  (`quantity x daily rate x days`); quantity and days must be greater than 0
- **Order workflow**: `Draft -> Confirmed -> Done`, or `Cancelled`
  - Confirm: checks every equipment is *available*, then sets it to *reserved*
  - Done: sets the equipment to *rented*
  - Cancel: releases reserved equipment back to *available*
  - Only draft orders can be deleted
- **Equipment actions**: move equipment to maintenance or make it available again
- **Customer smart button** (`res.partner`): number of rentals with a shortcut to the customer's orders
- **Rental report wizard** (`rental.report.wizard`), opened from the rental orders list/form or from a customer form (customer pre-filled):
  - Filters: date range (on the order date, in the user's timezone), customer (optional), order status (confirmed + done, confirmed, done, cancelled, all) and equipment tags
  - Output: **PDF** (orders grouped by customer with subtotals and a grand total) or **Excel** (a *Summary* sheet with one row per order and a *Details* sheet with one row per equipment line, both with totals)
  - Shows an error when no rental matches the filters
- **Security**: dedicated groups and access rights (`security/`)
- **Arabic translation** (`i18n/ar.po`)
- **JSON API** (see below)
- **Automated tests** (`tests/`, see below)

## Requirements

- Odoo 19 Community
- Python 3.12
- PostgreSQL
- Python packages: `xlsxwriter` (Excel report) and `pytz`, both included in Odoo's requirements
- Depends on: `base`, `mail`

## Installation

1. Place `training_rental` inside your `custom_addons` folder.
2. Add that folder to `addons_path` in `odoo.conf`.
3. Install the module (replace `<database>` with your database name):

```bash
python odoo-bin -c odoo.conf -d <database> -i training_rental
```

To apply later changes:

```bash
python odoo-bin -c odoo.conf -d <database> -u training_rental
```

> Customers must carry a partner tag named **Customer** to be selectable on an order.

## Translation (Arabic)

The Arabic translation lives in `i18n/ar.po` (template: `i18n/training_rental.pot`).

1. Enable Arabic: *Settings -> Translations -> Languages*.
2. Load the translation, either by installing the language or by running:

```bash
python odoo-bin -c odoo.conf -d <database> -u training_rental --i18n-overwrite
```

To regenerate the template after adding new strings (also covers the XML views, menus and report):

```bash
python odoo-bin -c odoo.conf -d <database> --modules=training_rental \
    --i18n-export=training_rental/i18n/training_rental.pot --log-level=warn
```

Then merge it into `ar.po` (for example with `msgmerge`) and translate the new entries.

## JSON API

Base path: `/api/rental`. All endpoints require an authenticated session and respect the
logged-in user's access rights. Responses are JSON; errors look like `{"error": "message"}`
with status `400` (validation), `403` (access denied) or `404` (not found).

Authenticate first and keep the session cookie:

```bash
curl -c cookies.txt -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","params":{"db":"<database>","login":"admin","password":"admin"}}' \
  http://localhost:8069/web/session/authenticate
```

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/rental/equipment` | List equipment. Params: `status`, `limit` (max 100), `offset` |
| GET | `/api/rental/equipment/<id>` | Equipment details |
| GET | `/api/rental/orders` | List orders. Params: `status`, `customer_id`, `limit`, `offset` |
| GET | `/api/rental/orders/<id>` | Order details with lines |
| POST | `/api/rental/orders` | Create a draft order |
| POST | `/api/rental/orders/<id>/confirm` | Confirm the order (reserves equipment) |
| POST | `/api/rental/orders/<id>/done` | Mark the order as done (equipment rented) |
| POST | `/api/rental/orders/<id>/cancel` | Cancel the order |

Examples:

```bash
# Available equipment
curl -b cookies.txt "http://localhost:8069/api/rental/equipment?status=available&limit=10"

# Create an order
curl -b cookies.txt -H "Content-Type: application/json" \
  -d '{"customer_id": 7, "lines": [{"equipment_id": 1, "quantity": 2, "rental_days": 3}]}' \
  http://localhost:8069/api/rental/orders

# Confirm it
curl -b cookies.txt -X POST http://localhost:8069/api/rental/orders/1/confirm
```

## Tests

The test suite covers the models, the customer smart button and the JSON API:

| File | Covers |
|------|--------|
| `tests/test_rental_equipment.py` | default status, daily rate > 0, unique code, maintenance / available actions, tags |
| `tests/test_rental_order.py` | line amounts and totals, positive quantity/days, sequence, confirm / done / cancel workflow, equipment status changes, delete rules, customer order count |
| `tests/test_res_partner.py` | `rental_count` (single and multiple partners) and the smart button action |
| `tests/test_api.py` | authentication, equipment list/filter/pagination/detail, order create/list/detail, workflow actions, validation and error codes |

Run the module tests on a database where the module is installed:

```bash
python odoo-bin -c odoo.conf -d <database> -u training_rental --test-tags /training_rental --stop-after-init
```

Run a single test class or method:

```bash
python odoo-bin -c odoo.conf -d <database> -u training_rental --test-tags /training_rental:TestRentalOrder --stop-after-init
python odoo-bin -c odoo.conf -d <database> -u training_rental --test-tags /training_rental:TestRentalOrder.test_confirm_reserves_equipment --stop-after-init
```

> The API tests log in as `admin`. If your access rights are restricted to a custom group,
> make sure the user used in `tests/test_api.py` belongs to it.

## Module structure

```
training_rental/
├── __init__.py
├── __manifest__.py
├── controllers/
│   ├── __init__.py
│   └── main.py              # JSON API
├── data/
│   └── ir_seq.xml           # rental.order sequence
├── i18n/
│   ├── training_rental.pot
│   └── ar.po                # Arabic translation
├── models/
│   ├── rental_equipment.py  # equipment + tags
│   ├── rental_order.py      # orders + lines
│   └── res_partner.py       # rental smart button
├── reports/
│   └── rental_report_templates.xml
├── security/
│   ├── security.xml
│   └── ir.model.access.csv
├── tests/
│   ├── common.py            # shared test data
│   ├── test_rental_equipment.py
│   ├── test_rental_order.py
│   ├── test_res_partner.py
│   └── test_api.py
├── views/
├── wizards/
│   ├── __init__.py
│   ├── rental_report_wizard.py
│   └── rental_report_wizard_views.xml
└── README.md
```