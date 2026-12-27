from django.contrib.auth.forms import AuthenticationForm

from accounts.forms import RegisterForm
from shop.forms import CartAddForm, CheckoutForm, ReviewForm
from .common import ShopTestCase, User, PASSWORD, CHECKOUT


class FormTests(ShopTestCase):
    def registration_data(self, **changes):
        return {
            "username": "new_buyer", "email": "new@example.test", "phone": "+70000000000",
            "password1": PASSWORD, "password2": PASSWORD, **changes,
        }

    def test_valid_registration_form(self):
        form = RegisterForm(data=self.registration_data())
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertTrue(User.objects.filter(pk=user.pk).exists())
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)

    def test_invalid_registration_form(self):
        for changes, field, code in [
            ({"username": "buyer"}, "username", "unique"),
            ({"email": "invalid"}, "email", "invalid"),
            ({"password2": "other"}, "password2", "password_mismatch"),
            ({"password1": "123", "password2": "123"}, "password2", "password_too_short"),
        ]:
            with self.subTest(field=field, code=code):
                form = RegisterForm(data=self.registration_data(**changes))
                self.assertFalse(form.is_valid())
                self.assertTrue(form.has_error(field, code), form.errors)

    def test_login_valid_and_invalid(self):
        self.assertTrue(AuthenticationForm(data={"username": "buyer", "password": PASSWORD}).is_valid())
        form = AuthenticationForm(data={"username": "buyer", "password": "wrong-password"})
        self.assertFalse(form.is_valid())
        self.assertTrue(form.has_error("__all__", "invalid_login"))

    def test_checkout_valid_and_invalid(self):
        form = CheckoutForm(data=CHECKOUT)
        self.assertTrue(form.is_valid())
        for field in CHECKOUT:
            with self.subTest(field=field):
                form = CheckoutForm(data={**CHECKOUT, field: "  "})
                self.assertFalse(form.is_valid())
                self.assertTrue(form.has_error(field, "required"))
        form = CheckoutForm(data={**CHECKOUT, "phone": "1" * 21})
        self.assertFalse(form.is_valid())
        self.assertTrue(form.has_error("phone", "max_length"))

    def test_review_form_validation(self):
        self.assertTrue(ReviewForm(data={"rating": 5, "text": "Хорошо"}).is_valid())
        for data, field, code in [
            ({"rating": 6, "text": "Хорошо"}, "rating", "max_value"),
            ({"rating": 0, "text": "Хорошо"}, "rating", "min_value"),
            ({"rating": "abc", "text": "Хорошо"}, "rating", "invalid"),
            ({"rating": 3, "text": ""}, "text", "required"),
            ({"rating": 3, "text": "x" * 1001}, "text", "max_length"),
        ]:
            with self.subTest(field=field, code=code):
                form = ReviewForm(data=data)
                self.assertFalse(form.is_valid())
                self.assertTrue(form.has_error(field, code), form.errors)

    def test_cart_quantity_validation(self):
        self.assertTrue(CartAddForm(data={"qty": 2}).is_valid())
        for qty in ("abc", "1.5", -1, 0, ""):
            with self.subTest(qty=qty):
                form = CartAddForm(data={"qty": qty})
                self.assertFalse(form.is_valid())
                self.assertIn("qty", form.errors)
