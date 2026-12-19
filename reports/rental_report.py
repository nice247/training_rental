from odoo import api, models


class ReportRentalCustomer(models.AbstractModel):
    _name = 'report.training_rental.report_rental_customer'
    _description = 'Rental Report (PDF)'

    @api.model
    def _get_report_values(self, docids, data=None):
        """Provide the wizards and their grouped rental data to the QWeb template."""
        wizards = self.env['rental.report.wizard'].browse(docids)
        return {
            'doc_ids': wizards.ids,
            'doc_model': 'rental.report.wizard',
            'docs': wizards,
            'report_data': {wizard.id: wizard._get_grouped_data() for wizard in wizards},
        }