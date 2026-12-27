from decimal import Decimal

from django.urls import reverse
from shop.models import Order, OrderItem
from .common import ShopTestCase, CHECKOUT


class CheckoutTests(ShopTestCase):
    def add(self, product, qty):
        return self.client.post(reverse("shop:cart_add", args=[product.pk]), {"qty": qty})

    def test_guest_full_purchase_cycle(self):
        self.assertEqual(Order.objects.count(), 0)
        self.assertRedirects(self.add(self.coffee, 2), reverse("shop:cart"))
        self.assertRedirects(self.add(self.other, 1), reverse("shop:cart"))
        page = self.client.get(reverse("shop:cart"))
        self.assertEqual(page.context["total"], Decimal("1550.00"))
        self.assertEqual(page.context["cart_count"], 3)
        response = self.client.post(reverse("shop:checkout"), CHECKOUT)
        self.assertRedirects(response, reverse("shop:product_list"))
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(OrderItem.objects.count(), 2)
        order = Order.objects.get()
        self.assertIsNone(order.user)
        self.assertEqual(order.status, Order.STATUS_NEW)
        self.assertEqual(order.customer_name, CHECKOUT["name"])
        self.assertEqual(order.phone, CHECKOUT["phone"])
        self.assertEqual(order.address, CHECKOUT["address"])
        self.assertEqual(order.total, Decimal("1550.00"))
        item = order.items.get(product=self.coffee)
        self.assertEqual(item.quantity, 2)
        self.assertEqual(item.price_at_moment, Decimal("450.00"))
        self.coffee.refresh_from_db()
        self.other.refresh_from_db()
        self.assertEqual(self.coffee.stock, 8)
        self.assertEqual(self.other.stock, 4)
        self.assertEqual(self.client.session.get("cart"), {})
        self.assertContains(self.client.get(reverse("shop:cart")), "Ваша корзина пуста")

    def test_authenticated_purchase_links_user(self):
        self.client.force_login(self.user)
        self.add(self.coffee, 1)
        self.client.post(reverse("shop:checkout"), CHECKOUT)
        self.assertEqual(Order.objects.get().user, self.user)
        self.assertEqual(self.user.orders.count(), 1)

    def test_cart_accumulation_and_remove(self):
        self.add(self.coffee, 2)
        self.add(self.coffee, 3)
        self.assertEqual(self.client.session["cart"], {str(self.coffee.pk): 5})
        self.assertRedirects(self.client.post(reverse("shop:cart_remove", args=[self.coffee.pk])), reverse("shop:cart"))
        self.assertEqual(self.client.session.get("cart"), {})
        self.assertEqual(Order.objects.count(), 0)

    def test_ajax_add_and_limit(self):
        url = reverse("shop:cart_add", args=[self.coffee.pk])
        response = self.client.post(url, {"qty": 2}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.json(), {"ok": True, "count": 2})
        response = self.client.post(url, {"qty": self.coffee.stock}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])
        self.assertEqual(self.client.session["cart"], {str(self.coffee.pk): 2})

    def test_invalid_quantity_rejected_without_state_change(self):
        for qty in ("abc", "1.5", "-1", "0", "99999"):
            with self.subTest(qty=qty):
                response = self.client.post(reverse("shop:cart_add", args=[self.coffee.pk]), {"qty": qty},
                                            HTTP_X_REQUESTED_WITH="XMLHttpRequest")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(self.client.session.get("cart", {}), {})
        self.assertEqual(self.client.post(reverse("shop:cart_add", args=[999999]), {"qty": 1}).status_code, 404)

    def test_invalid_quantity_regular_form_shows_message(self):
        response = self.client.post(reverse("shop:cart_add", args=[self.coffee.pk]),
                                    {"qty": 0}, follow=True)
        self.assertContains(response, "Укажите целое положительное количество")
        self.assertEqual(self.client.session.get("cart", {}), {})

    def test_invalid_checkout_does_not_create_order(self):
        self.add(self.coffee, 2)
        response = self.client.post(reverse("shop:checkout"), {**CHECKOUT, "address": ""}, follow=True)
        self.assertContains(response, "Адрес доставки")
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)
        self.coffee.refresh_from_db()
        self.assertEqual(self.coffee.stock, 10)
        self.assertEqual(self.client.session["cart"], {str(self.coffee.pk): 2})

    def test_out_of_stock_checkout_is_atomic(self):
        self.add(self.coffee, 2)
        self.add(self.other, 5)
        self.other.stock = 4
        self.other.save()
        response = self.client.post(reverse("shop:checkout"), CHECKOUT, follow=True)
        self.assertContains(response, "недостаточно на складе")
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)
        self.coffee.refresh_from_db()
        self.assertEqual(self.coffee.stock, 10)
        self.assertEqual(len(self.client.session["cart"]), 2)

    def test_empty_cart_prevents_duplicate_order(self):
        response = self.client.post(reverse("shop:checkout"), CHECKOUT, follow=True)
        self.assertContains(response, "Корзина пуста")
        self.assertEqual(Order.objects.count(), 0)
        self.add(self.coffee, 1)
        self.client.post(reverse("shop:checkout"), CHECKOUT)
        self.client.post(reverse("shop:checkout"), CHECKOUT)
        self.assertEqual(Order.objects.count(), 1)
