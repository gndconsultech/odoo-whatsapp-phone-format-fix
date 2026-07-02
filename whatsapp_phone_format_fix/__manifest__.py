{
    'name': 'WhatsApp Phone Format Fix',
    'version': '19.0.1.0.0',
    'summary': "Fix WhatsApp reply errors for phone numbers with a leading zero in the national number (e.g. Ivory Coast +225 0X XX XX XX XX)",
    'description': """
WhatsApp Phone Format Fix
=========================

**Problem**

When a customer replies to a WhatsApp template message, Odoo creates a Discussion
channel for the conversation. However, for countries whose mobile numbers have a
leading zero in the national part (e.g. Ivory Coast: +225 **0**7 00 00 00 00),
Odoo incorrectly strips that leading zero when storing the channel phone number.

This causes two symptoms:
- Replies from the channel fail with a "phone number format" error.
- Two separate channels are created (one receiving customer messages, one for
  outbound), because the stored number no longer matches the incoming number.

**Root cause**

``wa_phone_format`` (``whatsapp/tools/phone_validation.py``) reconstructs the
WhatsApp number from the integer field ``national_number``. Python integers drop
leading zeros, and the ``italian_leading_zero`` flag is not enabled for the
affected countries in the phonenumbers metadata.

**Fix**

This module overrides the two model methods that call ``wa_phone_format`` with
``force_format="WHATSAPP"``:

- ``whatsapp.message._compute_mobile_number_formatted``
- ``discuss.channel._get_whatsapp_channel``

Both methods now derive the WhatsApp format from the E164 result by simply
stripping the leading ``+``, which already contains all digits including the
leading zero.

**Affected countries (non-exhaustive)**

Any country where mobile numbers start with 0 and the phonenumbers library does
not set ``italian_leading_zero``: Ivory Coast (CI, +225), and potentially others.
    """,
    'author': 'Consultech',
    'website': 'https://www.consultech.ci',
    'license': 'LGPL-3',
    'category': 'Technical',
    'depends': ['whatsapp'],
    'auto_install': False,
    'installable': True,
}
