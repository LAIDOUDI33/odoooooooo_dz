# Part of Odoo. See LICENSE file for full copyright and licensing details.
from odoo import Command, _
from . import controllers
from . import models
from . import wizard


def post_init_hook(env):
    # Create a primary calendar for each user
    users = env['res.users'].search([('calendar_users', 'not any', [('is_primary', '=', True)])])
    env['calendar.calendar'].create([
        {
            'calendar_default_privacy': user.res_users_settings_id.calendar_default_privacy or
                env['ir.config_parameter'].sudo().get_str('calendar.default_privacy', 'public'),
            'calendar_users': [Command.create({
                'user_id': user.id,
                'is_primary': True,
                'access_role': 'owner',
                'is_filter_active': True,
                'is_filter_checked': True,
                'label': _('Primary Calendar'),
            })],
        }
        for user in users
    ])
