# pylint: disable=attribute-defined-outside-init

from decimal import Decimal as D

from django.test import TestCase

from oscar.apps.order.models import Order, OrderNote
from oscar.test.factories import UserFactory
from oscar.test.factories.order import (
    BillingAddressFactory,
    OrderFactory,
    ShippingAddressFactory,
)

PII = [
    "Jane",
    "Doe",
    "42 Secret Lane",
    "N1 9GU",
    "+442071234567",
    "jane.doe@example.com",
]


class TestOrderPersonalDataErasure(TestCase):
    """
    Deleting an account must not leave the customer's personal data behind on
    the orders that are kept as financial records.
    """

    def setUp(self):
        self.user = UserFactory(
            email="jane.doe@example.com",
            first_name="Jane",
            last_name="Doe",
        )
        self.shipping_address = ShippingAddressFactory(
            first_name="Jane",
            last_name="Doe",
            line1="42 Secret Lane",
            line2="Flat 3",
            line4="London",
            postcode="N1 9GU",
            phone_number="+442071234567",
            notes=(
                "If nobody answers, leave it with the porter and text Jane on "
                "+442071234567."
            ),
        )
        self.billing_address = BillingAddressFactory(
            first_name="Jane",
            last_name="Doe",
            line1="42 Secret Lane",
            line2="Flat 3",
            line4="London",
            postcode="N1 9GU",
        )
        self.order = OrderFactory(
            user=self.user,
            shipping_address=self.shipping_address,
            billing_address=self.billing_address,
            guest_email="jane.doe@example.com",
        )
        self.note = OrderNote.objects.create(
            order=self.order,
            user=self.user,
            note_type="Customer",
            message=(
                "Spoke to Jane Doe about the courier delay. She asked for updates "
                "at jane.doe@example.com or on +442071234567. Parcel to go to "
                "42 Secret Lane if she is out."
            ),
        )
        # A note without an owning user must be anonymised too.
        self.anonymous_note = OrderNote.objects.create(
            order=self.order,
            user=None,
            note_type="System",
            message="Customer Jane Doe called from +442071234567.",
        )
        self.order_number = self.order.number
        self.total_incl_tax = self.order.total_incl_tax
        self.total_excl_tax = self.order.total_excl_tax

    def _assert_no_pii(self, value):
        value = value or ""
        for fragment in PII:
            self.assertNotIn(fragment, value)

    def test_order_row_is_kept_with_its_totals(self):
        self.user.delete()

        order = Order.objects.get(number=self.order_number)
        self.assertEqual(order.total_incl_tax, self.total_incl_tax)
        self.assertEqual(order.total_excl_tax, self.total_excl_tax)
        self.assertEqual(order.currency, "GBP")

    def test_shipping_address_is_anonymised(self):
        self.user.delete()

        address = Order.objects.get(number=self.order_number).shipping_address
        self.assertIsNotNone(address)
        for field in (
            "first_name",
            "last_name",
            "line1",
            "line2",
            "line3",
            "line4",
            "postcode",
            "notes",
            "search_text",
        ):
            self._assert_no_pii(getattr(address, field))
        self._assert_no_pii(str(address.phone_number))

    def test_billing_address_is_anonymised(self):
        self.user.delete()

        address = Order.objects.get(number=self.order_number).billing_address
        self.assertIsNotNone(address)
        for field in ("first_name", "last_name", "line1", "postcode"):
            self._assert_no_pii(getattr(address, field))

    def test_guest_email_is_anonymised(self):
        self.user.delete()

        order = Order.objects.get(number=self.order_number)
        self._assert_no_pii(order.guest_email)

    def test_order_notes_are_anonymised(self):
        self.user.delete()

        for note in OrderNote.objects.filter(order__number=self.order_number):
            self._assert_no_pii(note.message)

    def test_other_users_orders_are_untouched(self):
        other_user = UserFactory(
            email="john.smith@example.com",
            first_name="John",
            last_name="Smith",
        )
        other_order = OrderFactory(
            user=other_user,
            shipping_address=ShippingAddressFactory(
                first_name="John", last_name="Smith", line1="1 Other Street"
            ),
        )

        self.user.delete()

        other_order.refresh_from_db()
        self.assertEqual(other_order.shipping_address.first_name, "John")
        self.assertEqual(other_order.shipping_address.last_name, "Smith")
        self.assertEqual(other_order.shipping_address.line1, "1 Other Street")
