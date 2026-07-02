from odoo import api, models
from odoo.addons.phone_validation.tools import phone_validation as base_phone_validation


class WhatsAppMessage(models.Model):
    _inherit = 'whatsapp.message'

    @api.depends('mobile_number')
    def _compute_mobile_number_formatted(self):
        """Override to preserve leading zeros in national phone numbers.

        The original implementation reconstructs the WhatsApp number from the
        integer field ``parsed.national_number``, which drops leading zeros for
        countries like Ivory Coast (e.g. 0702345678 becomes 702345678). The
        ``italian_leading_zero`` flag that normally compensates for this is not
        enabled in the phonenumbers metadata for these countries.

        Fix: convert to E164 first (which phonenumbers formats correctly, with
        the leading zero) then strip the leading '+'.
        """
        for message in self:
            if not message.mobile_number:
                message.mobile_number_formatted = ''
                continue

            recipient_partner = (
                message.mail_message_id.partner_ids[0]
                if message.mail_message_id.partner_ids
                else self.env['res.partner']
            )
            country = (
                recipient_partner.country_id
                if recipient_partner.country_id
                else self.env.company.country_id
            )

            try:
                e164 = base_phone_validation.phone_format(
                    message.mobile_number,
                    country.code,
                    country.phone_code,
                    force_format='E164',
                    raise_exception=True,
                )
                message.mobile_number_formatted = e164.lstrip('+')
            except Exception:
                message.mobile_number_formatted = ''
