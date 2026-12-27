from django.contrib.auth.hashers import identify_hasher
from django.test import Client, override_settings
from django.urls import reverse
from django.utils.html import escape

from .common import ShopTestCase, PASSWORD, User
from shop.models import Product, Review


class SecurityTests(ShopTestCase):
    def test_password_hash_persisted(self):
        user = User.objects.get(pk=self.user.pk)
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(user.check_password("wrong"))
        self.assertEqual(identify_hasher(user.password).algorithm, "pbkdf2_sha256")

    def test_sql_injection_search_and_login_are_data(self):
        sample = "' OR '1'='1"
        count = Product.objects.count()
        response = self.client.get(reverse("shop:product_list"), {"q": sample})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["products"]), [])
        self.assertEqual(Product.objects.count(), count)
        response = self.client.post(reverse("accounts:login"), {"username": sample, "password": sample})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_xss_input_rendered_escaped(self):
        sample = "<script>alert('test')</script>"
        self.client.force_login(self.user)
        url = reverse("shop:product_detail", args=[self.coffee.slug])
        self.client.post(url, {"rating": 5, "text": sample})
        self.assertEqual(Review.objects.get().text, sample)
        response = self.client.get(url)
        self.assertContains(response, escape(sample))
        self.assertNotContains(response, sample)
        response = self.client.get(reverse("shop:product_list"), {"q": sample})
        self.assertContains(response, escape(sample))
        self.assertNotContains(response, sample)

    def test_security_headers_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        url = reverse("shop:product_list")
        response = client.get(url)
        self.assertIn("script-src 'self'", response["Content-Security-Policy"])
        self.assertIn("DENY", response["X-Frame-Options"])
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["Referrer-Policy"], "same-origin")
        add_url = reverse("shop:cart_add", args=[self.coffee.pk])
        self.assertEqual(client.post(add_url, {"qty": 1}).status_code, 403)
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post(add_url, {"qty": 1, "csrfmiddlewaretoken": token}).status_code, 302)
        self.assertEqual(client.get(add_url).status_code, 405)
        self.assertEqual(client.get(reverse("shop:cart_remove", args=[self.coffee.pk])).status_code, 405)

    @override_settings(DEBUG=False)
    def test_custom_404_without_debug(self):
        response = self.client.get("/not-found/")
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Страница не найдена", status_code=404)
        self.assertNotContains(response, "Using the URLconf", status_code=404)
