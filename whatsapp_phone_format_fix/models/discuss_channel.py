from markupsafe import Markup

from odoo import api, Command, models, tools, _
from odoo.addons.phone_validation.tools import phone_validation as base_phone_validation


class DiscussChannel(models.Model):
    _inherit = 'discuss.channel'

    @api.returns('self')
    def _get_whatsapp_channel(self, whatsapp_number, wa_account_id, sender_name=False,
                              create_if_not_found=False, related_message=False):
        """Override to preserve leading zeros when formatting the WhatsApp number.

        The original uses wa_phone_format(..., force_format="WHATSAPP") which
        reconstructs the number from the integer national_number field, silently
        dropping the leading zero (e.g. +2250702345678 -> 225702345678 instead of
        2250702345678). This causes the stored whatsapp_number to be 9 digits
        instead of the required 10 for Ivory Coast, making replies impossible.

        Fix: use E164 as the intermediate format (which phonenumbers handles
        correctly) then strip the leading '+' to obtain the WhatsApp format.
        """
        base_number = whatsapp_number if whatsapp_number.startswith('+') else f'+{whatsapp_number}'
        wa_number = base_number.lstrip('+')

        # Derive WhatsApp format from E164 to preserve leading zeros.
        company_country = self.env.company.country_id
        try:
            e164 = base_phone_validation.phone_format(
                base_number,
                company_country.code,
                company_country.phone_code,
                force_format='E164',
                raise_exception=True,
            )
            wa_formatted = e164.lstrip('+')
        except Exception:
            wa_formatted = wa_number

        related_record = False
        responsible_partners = self.env['res.partner']
        channel_domain = [
            ('whatsapp_number', '=', wa_formatted),
            ('wa_account_id', '=', wa_account_id.id),
        ]
        if related_message:
            related_record = self.env[related_message.model].browse(related_message.res_id)
            responsible_partners = related_record._whatsapp_get_responsible(
                related_message=related_message,
                related_record=related_record,
                whatsapp_account=wa_account_id,
            ).partner_id

        channel = self.sudo().search(channel_domain, order='create_date desc', limit=1)
        if responsible_partners:
            channel = channel.filtered(
                lambda c: all(r in c.channel_member_ids.partner_id for r in responsible_partners)
            )

        partners_to_notify = responsible_partners
        record_name = related_message.record_name
        if not record_name and related_message and related_message.res_id:
            record_name = self.env[related_message.model].browse(related_message.res_id).display_name

        if not channel and create_if_not_found:
            channel = self.sudo().with_context(tools.clean_context(self.env.context)).create({
                'name': f"{wa_formatted} ({record_name})" if record_name else wa_formatted,
                'channel_type': 'whatsapp',
                'whatsapp_number': wa_formatted,
                'whatsapp_partner_id': self.env['res.partner']._find_or_create_from_number(
                    wa_formatted, sender_name).id,
                'wa_account_id': wa_account_id.id,
            })
            partners_to_notify += channel.whatsapp_partner_id
            if related_message:
                info = _("Related %(model_name)s: ",
                         model_name=self.env['ir.model']._get(related_message.model).display_name)
                url = Markup('{base_url}/odoo/{model}/{res_id}').format(
                    base_url=self.get_base_url(),
                    model=related_message.model,
                    res_id=related_message.res_id,
                )
                related_record_name = related_message.record_name
                if not related_record_name:
                    related_record_name = self.env[related_message.model].browse(
                        related_message.res_id).display_name
                channel.message_post(
                    body=Markup('<p>{info}<a target="_blank" href="{url}">{name}</a></p>').format(
                        info=info, url=url, name=related_record_name),
                    message_type='comment',
                    author_id=self.env.ref('base.partner_root').id,
                    subtype_xmlid='mail.mt_note',
                )
                if hasattr(related_record, 'message_post'):
                    info = _("A new WhatsApp channel is created for this document")
                    url = Markup('{base_url}/odoo/discuss.channel/{channel_id}').format(
                        base_url=self.get_base_url(), channel_id=channel.id)
                    related_record.message_post(
                        author_id=self.env.ref('base.partner_root').id,
                        body=Markup(
                            '<p>{info} <a target="_blank" class="o_whatsapp_channel_redirect"'
                            ' data-oe-id="{channel_id}" href="{url}">{channel_name}</a></p>'
                        ).format(info=info, url=url, channel_id=channel.id,
                                 channel_name=channel.display_name),
                        message_type='comment',
                        subtype_xmlid='mail.mt_note',
                    )
            if partners_to_notify == channel.whatsapp_partner_id and wa_account_id.notify_user_ids.partner_id:
                partners_to_notify += wa_account_id.notify_user_ids.partner_id
            channel.channel_member_ids = (
                [Command.clear()]
                + [Command.create({'partner_id': p.id}) for p in partners_to_notify]
            )
            channel._broadcast(partners_to_notify.ids)
        return channel
