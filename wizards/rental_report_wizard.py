import io
from datetime import datetime, time

import pytz
import xlsxwriter

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

PDF_REPORT_XMLID = 'training_rental.action_report_rental_customer'
XLSX_MIMETYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
STATUS_MAP = {
    'active': ['confirmed', 'done'],
    'confirmed': ['confirmed'],
    'done': ['done'],
    'cancel': ['cancel'],
}


class RentalReportWizard(models.TransientModel):
    _name = 'rental.report.wizard'
    _description = 'Rental Report Wizard'

    date_from = fields.Date(
        string='From',
        required=True,
        default=lambda self: fields.Date.context_today(self).replace(day=1),
    )
    date_to = fields.Date(
        string='To',
        required=True,
        default=fields.Date.context_today,
    )
    customer_id = fields.Many2one(
        'res.partner',
        string='Customer',
        help='Leave empty to include all customers.',
    )
    status_filter = fields.Selection(
        [
            ('active', 'Confirmed + Done'),
            ('confirmed', 'Confirmed'),
            ('done', 'Done'),
            ('cancel', 'Cancelled'),
            ('all', 'All'),
        ],
        string='Order Status',
        required=True,
        default='active',
    )
    tag_ids = fields.Many2many(
        'equipment.tag',
        string='Equipment Tags',
        help='Only equipment lines having one of these tags are included.',
    )
    output_format = fields.Selection(
        [('pdf', 'PDF'), ('xlsx', 'Excel')],
        string='Output',
        required=True,
        default='xlsx',
    )

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        """Ensure the start date is not after the end date."""
        for wizard in self:
            if wizard.date_from > wizard.date_to:
                raise ValidationError(_("'From' date must be before or equal to 'To' date."))

    def _get_utc_range(self):
        """Convert the date range to a UTC datetime range using the user's timezone."""
        self.ensure_one()
        tz = pytz.timezone(self.env.user.tz or 'UTC')
        start = tz.localize(datetime.combine(self.date_from, time.min))
        end = tz.localize(datetime.combine(self.date_to, time.max))
        return (
            start.astimezone(pytz.utc).replace(tzinfo=None),
            end.astimezone(pytz.utc).replace(tzinfo=None),
        )

    def _get_order_domain(self):
        """Build the rental order search domain from the wizard filters."""
        self.ensure_one()
        start, end = self._get_utc_range()
        domain = [('order_date', '>=', start), ('order_date', '<=', end)]
        if self.customer_id:
            domain.append(('customer_id', '=', self.customer_id.id))
        if self.status_filter in STATUS_MAP:
            domain.append(('status', 'in', STATUS_MAP[self.status_filter]))
        return domain

    def _get_report_data(self):
        """Return one dict per matching order with its tag-filtered lines and total."""
        self.ensure_one()
        orders = self.env['rental.order'].search(
            self._get_order_domain(), order='order_date, id'
        )
        status_labels = dict(orders._fields['status']._description_selection(self.env))
        data = []
        for order in orders:
            lines = order.line_ids
            if self.tag_ids:
                lines = lines.filtered(lambda line: line.equipment_id.tag_ids & self.tag_ids)
            if not lines:
                continue
            data.append({
                'order': order,
                'lines': lines,
                'total': sum(lines.mapped('amount')),
                'status_label': status_labels.get(order.status, order.status),
            })
        return data

    def _get_grouped_data(self):
        """Group the report data by customer with subtotals and a grand total."""
        self.ensure_one()
        groups = {}
        for item in self._get_report_data():
            customer = item['order'].customer_id
            group = groups.setdefault(
                customer, {'customer': customer, 'orders': [], 'total': 0.0}
            )
            group['orders'].append(item)
            group['total'] += item['total']
        ordered = sorted(groups.values(), key=lambda g: g['customer'].display_name or '')
        return {'groups': ordered, 'total': sum(g['total'] for g in ordered)}

    def action_generate(self):
        """Generate the report as PDF or Excel according to the selected output."""
        self.ensure_one()
        data = self._get_report_data()
        if not data:
            raise UserError(_("No rentals found for the selected filters."))
        if self.output_format == 'pdf':
            return self.env.ref(PDF_REPORT_XMLID).report_action(self)
        return self._action_download_xlsx(data)

    def _action_download_xlsx(self, data):
        """Save the Excel report as an attachment and return its download action."""
        self.ensure_one()
        attachment = self.env['ir.attachment'].create({
            'name': f"rental_report_{self.date_from}_{self.date_to}.xlsx",
            'type': 'binary',
            'raw': self._generate_xlsx(data),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': XLSX_MIMETYPE,
        })
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }

    def _local_dt(self, value):
        """Convert a UTC datetime to a naive datetime in the user's timezone."""
        return fields.Datetime.context_timestamp(self, value).replace(tzinfo=None)

    def _generate_xlsx(self, data):
        """Build the Excel workbook with a summary sheet and a details sheet."""
        self.ensure_one()
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        title_fmt = workbook.add_format({'bold': True, 'font_size': 14})
        header_fmt = workbook.add_format({
            'bold': True, 'bg_color': '#D9E1F2', 'border': 1,
            'align': 'center', 'valign': 'vcenter',
        })
        text_fmt = workbook.add_format({'border': 1})
        date_fmt = workbook.add_format({'border': 1, 'num_format': 'yyyy-mm-dd hh:mm'})
        int_fmt = workbook.add_format({'border': 1, 'num_format': '0'})
        money_fmt = workbook.add_format({'border': 1, 'num_format': '#,##0.00'})
        total_label_fmt = workbook.add_format({'bold': True, 'top': 2, 'align': 'right'})
        total_money_fmt = workbook.add_format({
            'bold': True, 'top': 2, 'num_format': '#,##0.00',
        })

        period = f"{self.date_from} → {self.date_to}"
        customer = self.customer_id.display_name or _("All customers")
        header_row = 3

        def _prepare(sheet, title, headers, widths):
            """Write the title, filters and header row of a sheet."""
            sheet.write(0, 0, title, title_fmt)
            sheet.write(1, 0, f"{_('Period')}: {period}    {_('Customer')}: {customer}")
            for col, (head, width) in enumerate(zip(headers, widths)):
                sheet.write(header_row, col, head, header_fmt)
                sheet.set_column(col, col, width)
            sheet.freeze_panes(header_row + 1, 0)

        def _write_total(sheet, label_col, amount_col, row_count, total):
            """Write the total row with a SUM formula under the amount column."""
            total_row = header_row + 1 + row_count
            sheet.write(total_row, label_col, _("Total"), total_label_fmt)
            if row_count:
                col_letter = xlsxwriter.utility.xl_col_to_name(amount_col)
                first = header_row + 2
                last = header_row + 1 + row_count
                sheet.write_formula(
                    total_row, amount_col,
                    f"=SUM({col_letter}{first}:{col_letter}{last})",
                    total_money_fmt, total,
                )
            else:
                sheet.write(total_row, amount_col, 0, total_money_fmt)

        # Sheet 1: one row per order
        summary = workbook.add_worksheet(_("Summary")[:31])
        headers = [_("Reference"), _("Order Date"), _("Customer"), _("Status"), _("Total")]
        _prepare(summary, _("Rental Report - Summary"), headers, [18, 20, 30, 14, 16])
        for idx, item in enumerate(data):
            order = item['order']
            row = header_row + 1 + idx
            summary.write(row, 0, order.name, text_fmt)
            summary.write_datetime(row, 1, self._local_dt(order.order_date), date_fmt)
            summary.write(row, 2, order.customer_id.display_name, text_fmt)
            summary.write(row, 3, item['status_label'], text_fmt)
            summary.write_number(row, 4, item['total'], money_fmt)
        _write_total(summary, 3, 4, len(data), sum(i['total'] for i in data))
        summary.autofilter(header_row, 0, header_row + len(data), 4)

        # Sheet 2: one row per equipment line
        details = workbook.add_worksheet(_("Details")[:31])
        headers = [
            _("Reference"), _("Order Date"), _("Customer"), _("Equipment"),
            _("Code"), _("Quantity"), _("Days"), _("Daily Rate"), _("Amount"),
        ]
        _prepare(details, _("Rental Report - Details"), headers,
                 [18, 20, 30, 28, 14, 10, 10, 14, 16])
        row_count = 0
        total = 0.0
        for item in data:
            order = item['order']
            for line in item['lines']:
                row = header_row + 1 + row_count
                details.write(row, 0, order.name, text_fmt)
                details.write_datetime(row, 1, self._local_dt(order.order_date), date_fmt)
                details.write(row, 2, order.customer_id.display_name, text_fmt)
                details.write(row, 3, line.equipment_id.name, text_fmt)
                details.write(row, 4, line.equipment_id.code, text_fmt)
                details.write_number(row, 5, line.quantity, int_fmt)
                details.write_number(row, 6, line.rental_days, int_fmt)
                details.write_number(row, 7, line.daily_rate, money_fmt)
                details.write_number(row, 8, line.amount, money_fmt)
                row_count += 1
                total += line.amount
        _write_total(details, 7, 8, row_count, total)
        details.autofilter(header_row, 0, header_row + row_count, 8)

        workbook.close()
        return output.getvalue()