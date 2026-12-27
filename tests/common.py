from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from shop.models import Category, Order, OrderItem, Product, Review

User = get_user_model()
PASSWORD = "Coffee-Test!872"
CHECKOUT = {"name": "Тестовый покупатель", "phone": "+70000000000", "address": "Тестовая улица, 1"}


class ShopTestCase(TestCase):
    """Независимые тестовые данные, создаваемые в тестовой БД Django."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="buyer", email="buyer@example.test", password=PASSWORD)
        cls.admin = User.objects.create_superuser(
            username="manager", email="admin@example.test", password=PASSWORD, role=User.ROLE_ADMIN,
        )
        cls.category = Category.objects.create(name="Зерновой", slug="beans")
        cls.other_category = Category.objects.create(name="Молотый", slug="ground")
        cls.coffee = Product.objects.create(
            category=cls.category, name="Arabica", slug="arabica", volume="250 г",
            roast="medium", price=Decimal("450.00"), stock=10, description="Шоколадные ноты",
        )
        cls.other = Product.objects.create(
            category=cls.other_category, name="Robusta", slug="robusta", volume="500 г",
            roast="dark", price=Decimal("650.00"), stock=5, description="Крепкий кофе",
        )

    def make_order(self):
        order = Order.objects.create(
            user=self.user, customer_name="Покупатель", phone="+70000000000",
            address="Тестовый адрес", total=Decimal("900.00"),
        )
        OrderItem.objects.create(order=order, product=self.coffee, quantity=2, price_at_moment=self.coffee.price)
        return order

    def make_review(self, text="Отличный кофе"):
        return Review.objects.create(product=self.coffee, author=self.user, rating=5, text=text)
