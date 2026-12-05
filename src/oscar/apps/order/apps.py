from django.contrib.auth import get_user_model
from django.db.models.signals import pre_delete
from django.utils.translation import gettext_lazy as _

from oscar.core.application import OscarConfig

#: Value written over personal data when the owning account is deleted.
ANONYMISED_VALUE = "[removed]"

#: Personal fields that may exist on an order address model.
ADDRESS_PERSONAL_FIELDS = (
    "first_name",
    "last_name",
    "line1",
    "line2",
    "line3",
    "line4",
    "postcode",
    "phone_number",
    "notes",
    "search_text",
)


def anonymise_order_personal_data(sender, instance, **kwargs):
    """
    Strip personal data from the orders of a user that is being deleted.

    Orders are financial records and are kept, but the personal fields on them
    (names, street lines, postcode, phone, guest email and delivery notes) must
    not outlive the account.
    """
    from oscar.apps.order.models import Order

    for order in Order.objects.filter(user=instance):
        for address in (order.shipping_address, order.billing_address):
            if address is None:
                continue
            for field in ADDRESS_PERSONAL_FIELDS:
                if hasattr(address, field):
                    setattr(address, field, "")
            address.save()
        if order.guest_email:
            order.guest_email = ""
            order.save(update_fields=["guest_email"])
        order.notes.update(message=ANONYMISED_VALUE)


class OrderConfig(OscarConfig):
    label = "order"
    name = "oscar.apps.order"
    verbose_name = _("Order")

    def ready(self):
        super().ready()
        pre_delete.connect(
            anonymise_order_personal_data,
            sender=get_user_model(),
            dispatch_uid="oscar_anonymise_order_personal_data",
        )
