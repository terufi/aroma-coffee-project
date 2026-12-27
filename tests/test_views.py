from django.urls import reverse
from .common import ShopTestCase, User, PASSWORD
from shop.models import Category, Product, Review


class ViewTests(ShopTestCase):
    def test_url_matrix_for_guest_user_and_admin(self):
        public = {
            reverse("shop:product_list"): 200,
            reverse("shop:product_detail", args=[self.coffee.slug]): 200,
            reverse("shop:product_detail", args=["missing"]): 404,
            reverse("shop:cart"): 200,
            reverse("shop:checkout"): 302,
            reverse("shop:cart_add", args=[self.coffee.pk]): 405,
            reverse("shop:cart_remove", args=[self.coffee.pk]): 405,
            reverse("accounts:login"): 200,
            reverse("accounts:register"): 200,
            reverse("accounts:logout"): 405,
            "/missing-page/": 404,
        }
        for account in (None, self.user, self.admin):
            self.client.logout()
            if account:
                self.client.force_login(account)
            expected = {
                **public,
                reverse("accounts:profile"): 200 if account else 302,
                reverse("admin:index"): 200 if account == self.admin else 302,
                reverse("shop:report"): 200 if account == self.admin else 302,
                reverse("shop:report_download"): 400 if account == self.admin else 302,
            }
            for path, code in expected.items():
                with self.subTest(user=account, path=path):
                    self.assertEqual(self.client.get(path).status_code, code)

    def test_register_redirect_and_session(self):
        response = self.client.post(reverse("accounts:register"), {
            "username": "new_buyer", "email": "new@example.test", "phone": "",
            "password1": PASSWORD, "password2": PASSWORD,
        })
        self.assertRedirects(response, reverse("shop:product_list"))
        user = User.objects.get(username="new_buyer")
        self.assertEqual(self.client.session["_auth_user_id"], str(user.pk))

    def test_registration_errors_rendered(self):
        response = self.client.post(reverse("accounts:register"), {
            "username": "buyer", "password1": PASSWORD, "password2": "different",
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].has_error("username"))
        self.assertContains(response, "errorlist")
        self.assertEqual(User.objects.filter(username="buyer").count(), 1)

    def test_login_logout_and_redirect(self):
        profile = reverse("accounts:profile")
        self.assertRedirects(self.client.get(profile), f"{reverse('accounts:login')}?next={profile}")
        response = self.client.post(reverse("accounts:login"), {"username": "buyer", "password": PASSWORD})
        self.assertRedirects(response, reverse("shop:product_list"))
        self.assertEqual(self.client.get(profile).status_code, 200)
        self.assertRedirects(self.client.post(reverse("accounts:logout")), reverse("shop:product_list"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_redirect_to_requested_page(self):
        response = self.client.post(reverse("accounts:login"), {
            "username": "buyer", "password": PASSWORD, "next": reverse("accounts:profile"),
        })
        self.assertRedirects(response, reverse("accounts:profile"))

    def test_bad_login_has_error(self):
        response = self.client.post(reverse("accounts:login"), {"username": "buyer", "password": "bad"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].has_error("__all__", "invalid_login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_review_requires_login_and_valid_user(self):
        url = reverse("shop:product_detail", args=[self.coffee.slug])
        response = self.client.post(url, {"rating": 5, "text": "Гость"})
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}")
        self.assertEqual(Review.objects.count(), 0)
        self.client.force_login(self.user)
        response = self.client.post(url, {"rating": 9, "text": "Ошибка"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["review_form"].has_error("rating", "max_value"))
        self.assertEqual(Review.objects.count(), 0)
        response = self.client.post(url, {"rating": 5, "text": "Хороший кофе"})
        self.assertRedirects(response, url)
        review = Review.objects.get()
        self.assertEqual(review.product, self.coffee)
        self.assertEqual(review.author, self.user)
        self.assertContains(self.client.get(url), "Хороший кофе")

    def test_admin_crud_category_via_http(self):
        self.client.force_login(self.admin)
        add = reverse("admin:shop_category_add")
        self.assertEqual(self.client.get(add).status_code, 200)
        response = self.client.post(add, {"name": "В капсулах", "slug": "capsules", "_save": "1"})
        listing = reverse("admin:shop_category_changelist")
        self.assertRedirects(response, listing)
        category = Category.objects.get(slug="capsules")
        change = reverse("admin:shop_category_change", args=[category.pk])
        self.assertContains(self.client.get(change), "В капсулах")
        response = self.client.post(change, {"name": "Капсулы", "slug": "capsules", "_save": "1"})
        self.assertRedirects(response, listing)
        category.refresh_from_db()
        self.assertEqual(category.name, "Капсулы")
        delete = reverse("admin:shop_category_delete", args=[category.pk])
        self.assertEqual(self.client.get(delete).status_code, 200)
        self.assertRedirects(self.client.post(delete, {"post": "yes"}), listing)
        self.assertFalse(Category.objects.filter(pk=category.pk).exists())

    def test_admin_crud_product_via_http(self):
        self.client.force_login(self.admin)
        data = {
            "name": "Espresso", "slug": "espresso", "category": self.category.pk,
            "volume": "250 г", "roast": "dark", "price": "520.00", "stock": 10,
            "description": "Тестовый товар", "_save": "1",
        }
        listing = reverse("admin:shop_product_changelist")
        self.assertRedirects(self.client.post(reverse("admin:shop_product_add"), data), listing)
        product = Product.objects.get(slug="espresso")
        self.assertContains(self.client.get(reverse("shop:product_detail", args=[product.slug])), "Espresso")
        change = reverse("admin:shop_product_change", args=[product.pk])
        self.assertRedirects(self.client.post(change, {**data, "stock": 15}), listing)
        product.refresh_from_db()
        self.assertEqual(product.stock, 15)
        delete = reverse("admin:shop_product_delete", args=[product.pk])
        self.assertRedirects(self.client.post(delete, {"post": "yes"}), listing)
        self.assertFalse(Product.objects.filter(pk=product.pk).exists())
        self.assertEqual(self.client.get(reverse("shop:product_detail", args=["espresso"])).status_code, 404)

    def test_admin_data_and_ordinary_user_access_denied(self):
        order = self.make_order()
        review = self.make_review()
        paths = [
            reverse("admin:accounts_user_changelist"),
            reverse("admin:shop_category_changelist"),
            reverse("admin:shop_product_changelist"),
            reverse("admin:shop_order_changelist"),
            reverse("admin:shop_order_change", args=[order.pk]),
            reverse("admin:shop_review_change", args=[review.pk]),
        ]
        self.client.force_login(self.user)
        for path in paths:
            self.assertEqual(self.client.get(path).status_code, 302)
        self.client.force_login(self.admin)
        for path in paths:
            self.assertEqual(self.client.get(path).status_code, 200)
        # Позиции заказа отображаются внутри карточки заказа администратора.
        self.assertContains(self.client.get(paths[4]), self.coffee.name)
