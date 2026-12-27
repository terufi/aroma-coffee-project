from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from shop.models import Product, Review
from .common import ShopTestCase


class CatalogTests(ShopTestCase):
    def results(self, **params):
        response = self.client.get(reverse("shop:product_list"), params)
        self.assertEqual(response.status_code, 200)
        return list(response.context["products"])

    def test_search_name_description_and_empty(self):
        self.assertEqual(self.results(q="ARAB"), [self.coffee])
        self.assertEqual(self.results(q="Шоколадные"), [self.coffee])
        self.assertEqual(self.results(q="неизвестный товар"), [])

    def test_category_roast_and_combined_filter(self):
        self.assertEqual(self.results(category=self.category.pk), [self.coffee])
        self.assertEqual(self.results(roast="dark"), [self.other])
        self.assertEqual(self.results(category=self.category.pk, roast="dark"), [])
        self.assertEqual(self.results(category="abc"), [])
        self.assertEqual(self.results(category="-1"), [])
        self.assertEqual(self.results(category="9" * 30), [])

    def test_price_sorting(self):
        self.assertEqual(self.results(sort="price"), [self.coffee, self.other])
        self.assertEqual(self.results(sort="-price"), [self.other, self.coffee])
        self.assertEqual(self.results(sort="invalid"), [self.coffee, self.other])

    def test_catalog_query_count_is_constant(self):
        def queries():
            with CaptureQueriesContext(connection) as q:
                response = self.client.get(reverse("shop:product_list"))
                self.assertEqual(response.status_code, 200)
            return len(q)
        base = queries()
        Product.objects.bulk_create([
            Product(category=self.category, name=f"Coffee {i}", slug=f"coffee-{i}",
                    volume="250 г", roast="light", price=100, stock=5)
            for i in range(30)
        ])
        self.assertLessEqual(queries(), base + 1)
        self.assertLessEqual(base, 6)

    def test_reviews_query_count_is_constant(self):
        url = reverse("shop:product_detail", args=[self.coffee.slug])
        self.make_review()
        def queries():
            with CaptureQueriesContext(connection) as q:
                self.assertEqual(self.client.get(url).status_code, 200)
            return len(q)
        base = queries()
        Review.objects.bulk_create([
            Review(product=self.coffee, author=self.user, rating=5, text=f"Review {i}")
            for i in range(30)
        ])
        self.assertLessEqual(queries(), base + 1)
        self.assertLessEqual(base, 6)
