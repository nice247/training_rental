import functools
import json

from odoo import Command, http
from odoo.exceptions import AccessError, MissingError, UserError, ValidationError
from odoo.http import request

MAX_LIMIT = 100


def _json(data, status=200):
    """Return a JSON response with the given data and HTTP status."""
    return request.make_json_response(data, status=status)


def _error(message, status=400):
    """Return a JSON error response with the given message and status."""
    return _json({'error': message}, status)


def _handle_errors(func):
    """Turn Odoo exceptions into clean JSON error responses."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        """Run the route and convert Odoo exceptions into JSON errors."""
        try:
            return func(*args, **kwargs)
        except AccessError as exc:
            return _error(str(exc), 403)
        except MissingError as exc:
            return _error(str(exc), 404)
        except (ValidationError, UserError) as exc:
            return _error(str(exc), 400)
    return wrapper


def _read_body():
    """Return the JSON body of the request as a dict, or None if it is invalid."""
    try:
        body = json.loads(request.httprequest.get_data() or b'{}')
    except ValueError:
        return None
    return body if isinstance(body, dict) else None


def _page_params(params):
    """Return the (limit, offset) pair of the query params, or (None, None) if invalid."""
    try:
        limit = min(max(int(params.get('limit', 20)), 1), MAX_LIMIT)
        offset = max(int(params.get('offset', 0)), 0)
    except ValueError:
        return None, None
    return limit, offset


def _equipment_to_dict(equipment):
    """Serialize an equipment record to a dictionary."""
    return {
        'id': equipment.id,
        'name': equipment.name,
        'code': equipment.code,
        'daily_rate': equipment.daily_rate,
        'status': equipment.status,
        'tags': equipment.tag_ids.mapped('name'),
    }


def _order_to_dict(order):
    """Serialize an order record, with its lines, to a dictionary."""
    return {
        'id': order.id,
        'reference': order.name,
        'customer': {'id': order.customer_id.id, 'name': order.customer_id.name},
        'status': order.status,
        'order_date': order.order_date and order.order_date.isoformat(),
        'total_price': order.total_price,
        'lines': [{
            'id': line.id,
            'equipment_id': line.equipment_id.id,
            'equipment': line.equipment_id.name,
            'quantity': line.quantity,
            'rental_days': line.rental_days,
            'daily_rate': line.daily_rate,
            'amount': line.amount,
        } for line in order.line_ids],
    }


class RentalAPI(http.Controller):
    """Simple JSON API. Requires an authenticated session (auth='user'),
    so the access rights of the logged-in user are always applied."""

    # ---------------------------------------------------------- Equipment
    @http.route('/api/rental/equipment', type='http', auth='user', methods=['GET'])
    @_handle_errors
    def equipment_list(self, **params):
        """List equipment. Filters: status, limit, offset."""
        Equipment = request.env['rental.equipment']
        domain = []
        status = params.get('status')
        if status:
            valid = dict(Equipment._fields['status'].selection)
            if status not in valid:
                return _error("Invalid status. Allowed: %s" % ', '.join(valid))
            domain.append(('status', '=', status))
        limit, offset = _page_params(params)
        if limit is None:
            return _error("'limit' and 'offset' must be integers.")
        return _json({
            'count': Equipment.search_count(domain),
            'results': [_equipment_to_dict(e) for e in
                        Equipment.search(domain, limit=limit, offset=offset, order='name')],
        })

    @http.route('/api/rental/equipment/<int:equipment_id>', type='http', auth='user', methods=['GET'])
    @_handle_errors
    def equipment_detail(self, equipment_id):
        """Return the details of one equipment."""
        equipment = request.env['rental.equipment'].browse(equipment_id)
        if not equipment.exists():
            return _error('Equipment not found.', 404)
        return _json(_equipment_to_dict(equipment))

    # ------------------------------------------------------------- Orders
    @http.route('/api/rental/orders', type='http', auth='user', methods=['GET'])
    @_handle_errors
    def order_list(self, **params):
        """List orders. Filters: status, customer_id, limit, offset."""
        Order = request.env['rental.order']
        domain = []
        if params.get('status'):
            domain.append(('status', '=', params['status']))
        if params.get('customer_id'):
            try:
                domain.append(('customer_id', '=', int(params['customer_id'])))
            except ValueError:
                return _error("'customer_id' must be an integer.")
        limit, offset = _page_params(params)
        if limit is None:
            return _error("'limit' and 'offset' must be integers.")
        return _json({
            'count': Order.search_count(domain),
            'results': [_order_to_dict(o) for o in
                        Order.search(domain, limit=limit, offset=offset, order='id desc')],
        })

    @http.route('/api/rental/orders/<int:order_id>', type='http', auth='user', methods=['GET'])
    @_handle_errors
    def order_detail(self, order_id):
        """Return the details of one order with its lines."""
        order = request.env['rental.order'].browse(order_id)
        if not order.exists():
            return _error('Order not found.', 404)
        return _json(_order_to_dict(order))

    @http.route('/api/rental/orders', type='http', auth='user', methods=['POST'], csrf=False)
    @_handle_errors
    def order_create(self):
        """Create a draft order.

        Body: {"customer_id": 7,
               "lines": [{"equipment_id": 1, "quantity": 2, "rental_days": 3}]}
        """
        body = _read_body()
        if body is None:
            return _error('Request body must be a valid JSON object.')
        customer_id, lines = body.get('customer_id'), body.get('lines')
        if not isinstance(customer_id, int) or not lines or not isinstance(lines, list):
            return _error("'customer_id' (integer) and a non-empty 'lines' list are required.")

        line_cmds = []
        for line in lines:
            if not isinstance(line, dict) or not isinstance(line.get('equipment_id'), int):
                return _error("Each line needs an integer 'equipment_id'.")
            line_cmds.append(Command.create({
                'equipment_id': line['equipment_id'],
                'quantity': line.get('quantity', 1),
                'rental_days': line.get('rental_days', 1),
            }))
        order = request.env['rental.order'].create({
            'customer_id': customer_id,
            'line_ids': line_cmds,
        })
        return _json(_order_to_dict(order), 201)

    @http.route('/api/rental/orders/<int:order_id>/<string:action>', type='http',
                auth='user', methods=['POST'], csrf=False)
    @_handle_errors
    def order_action(self, order_id, action):
        """Run a workflow action: confirm | done | cancel."""
        actions = {'confirm': 'action_confirm', 'done': 'action_done', 'cancel': 'action_cancel'}
        if action not in actions:
            return _error("Unknown action. Allowed: %s" % ', '.join(actions), 404)
        order = request.env['rental.order'].browse(order_id)
        if not order.exists():
            return _error('Order not found.', 404)
        getattr(order, actions[action])()
        return _json(_order_to_dict(order))