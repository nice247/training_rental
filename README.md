# Training Rental

A custom Odoo 19 Community module for managing equipment rentals, built as a training project.

## Features

- **Equipment** (`rental.equipment`): name, code, daily rate, status (available / rented / maintenance), active flag
- **Rental Orders** (`rental.order`): name, customer, start date, end date, notes
- List, form and search views for both models
- Menus and access rights for internal users

## Requirements

- Odoo 19 Community
- Python 3.12
- PostgreSQL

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

## Module structure

```
training_rental/
├── __init__.py
├── __manifest__.py
├── models/
├── security/
│   └── ir.model.access.csv
└── views/
```

## Roadmap

- Order lines and equipment tags
- Computed totals and validation rules
- Order workflow and automatic sequence
- Customer smart button and chatter
# training_rental
