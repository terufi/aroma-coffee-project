from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from shop.models import Category, Order, OrderItem, Product, Review
from .common import ShopTestCase, User, PASSWORD


class ModelTests(ShopTestCase):
    def test_save_all_models_and_fields(self):
        order = self.make_order()
        review = self.make_review()
        item = order.items.get()
        self.assertEqual(User.objects.get(pk=self.user.pk).role, User.ROLE_USER)
        self.assertEqual(Category.objects.get(pk=self.category.pk).name, "Зерновой")
        self.assertEqual(Product.objects.get(pk=self.coffee.pk).price, Decimal("450.00"))
        self.assertEqual(Order.objects.get(pk=order.pk).status, Order.STATUS_NEW)
        self.assertEqual(OrderItem.objects.get(pk=item.pk).line_total(), Decimal("900.00"))
        self.assertEqual(Review.objects.get(pk=review.pk).text, "Отличный кофе")
        self.assertEqual(str(self.category), self.category.name)
        self.assertEqual(str(self.coffee), self.coffee.name)
        self.assertFalse(self.user.is_shop_admin())
        self.assertTrue(self.admin.is_shop_admin())

    def test_foreign_key_and_reverse_relations(self):
        order = self.make_order()
        review = self.make_review()
        item = order.items.get()
        self.assertEqual(self.category.products.get(), self.coffee)
        self.assertEqual(self.user.orders.get(), order)
        self.assertEqual(item.product, self.coffee)
        self.assertEqual(self.coffee.order_items.get(), item)
        self.assertEqual(self.coffee.reviews.get(), review)
        self.assertEqual(review.author, self.user)

    def test_user_many_to_many_groups_and_permissions(self):
        group = Group.objects.create(name="Покупатели")
        permission = Permission.objects.get(content_type__app_label="shop", codename="view_product")
        self.user.groups.add(group)
        self.user.user_permissions.add(permission)
        self.assertEqual(self.user.groups.get(), group)
        self.assertEqual(group.user_set.get(), self.user)
        self.assertEqual(self.user.user_permissions.get(), permission)
        self.assertTrue(self.user.has_perm("shop.view_product"))

    def test_timestamps_for_every_model(self):
        order = self.make_order()
        objects = [self.user, self.category, self.coffee, order, order.items.get(), self.make_review()]
        for obj in objects:
            with self.subTest(model=obj.__class__.__name__):
                obj.refresh_from_db()
                created, updated = obj.created_at, obj.updated_at
                self.assertTrue(timezone.is_aware(created))
                self.assertTrue(timezone.is_aware(updated))
                self.assertGreaterEqual(updated, created)
                later = updated + timedelta(seconds=10)
                with patch("django.utils.timezone.now", return_value=later):
                    obj.save()
                obj.refresh_from_db()
                self.assertEqual(obj.created_at, created)
                self.assertEqual(obj.updated_at, later)

    def test_unique_category_name_and_slug(self):
        for name, slug in [("Зерновой", "new"), ("Новая", "beans")]:
            with self.subTest(name=name, slug=slug):
                with self.assertRaises(ValidationError):
                    Category(name=name, slug=slug).full_clean()
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Category.objects.create(name=name, slug=slug)

    def test_unique_product_slug_and_username(self):
        duplicate = Product(
            category=self.category, name="Другой", slug="arabica", volume="1 кг",
            roast="dark", price=1, stock=1,
        )
        with self.assertRaises(ValidationError) as error:
            duplicate.full_clean()
        self.assertIn("slug", error.exception.message_dict)
        with self.assertRaises(IntegrityError), transaction.atomic():
            duplicate.save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username=self.user.username, password=PASSWORD)

    def test_invalid_model_fields(self):
        self.coffee.stock = -1
        self.coffee.roast = "invalid"
        with self.assertRaises(ValidationError) as error:
            self.coffee.full_clean()
        self.assertIn("stock", error.exception.message_dict)
        self.assertIn("roast", error.exception.message_dict)
        for rating in (0, 6):
            with self.subTest(rating=rating):
                with self.assertRaises(ValidationError) as error:
                    Review(product=self.coffee, author=self.user, rating=rating, text="Текст").full_clean()
                self.assertIn("rating", error.exception.message_dict)
        order = self.make_order()
        with self.assertRaises(ValidationError) as error:
            OrderItem(order=order, product=self.coffee, quantity=0, price_at_moment=450).full_clean()
        self.assertIn("quantity", error.exception.message_dict)
        order.status = "unknown"
        with self.assertRaises(ValidationError) as error:
            order.full_clean()
        self.assertIn("status", error.exception.message_dict)

    def test_on_delete_protect_cascade_and_set_null(self):
        order = self.make_order()
        item_pk = order.items.get().pk
        review_pk = self.make_review().pk
        with self.assertRaises(ProtectedError):
            self.category.delete()
        with self.assertRaises(ProtectedError):
            self.coffee.delete()
        self.user.delete()
        order.refresh_from_db()
        self.assertIsNone(order.user_id)
        self.assertFalse(Review.objects.filter(pk=review_pk).exists())
        order.delete()
        self.assertFalse(OrderItem.objects.filter(pk=item_pk).exists())
