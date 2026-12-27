from datetime import datetime
from io import BytesIO

from django.urls import reverse
from openpyxl import load_workbook

from .common import ShopTestCase


class ReportTests(ShopTestCase):
    def setUp(self):
        self.url = reverse("shop:report_download")

    def export(self, **params):
        response = self.client.get(self.url, params)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        self.assertIn("aroma_report.xlsx", response["Content-Disposition"])
        return load_workbook(BytesIO(response.content))

    def test_only_staff_can_export(self):
        params = {"tables": ["products"], "fields_products": ["name"]}
        for account in (None, self.user):
            self.client.logout()
            if account:
                self.client.force_login(account)
            self.assertEqual(self.client.get(self.url, params).status_code, 302)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.url, params).status_code, 200)

    def test_selected_sheets_and_columns_only(self):
        order = self.make_order()
        self.make_review()
        self.client.force_login(self.admin)
        workbook = self.export(tables=["products", "orders"], fields_products=["name", "price"],
                               fields_orders=["id", "total", "created_at"])
        self.assertEqual(workbook.sheetnames, ["Товары", "Заказы"])
        products = workbook["Товары"]
        self.assertEqual(list(products.values), [("Название", "Цена"), ("Arabica", 450), ("Robusta", 650)])
        self.assertTrue(products["A1"].font.bold)
        self.assertEqual(products.max_column, 2)
        rows = list(workbook["Заказы"].values)
        self.assertEqual(rows[0], ("ID", "Сумма", "Создан"))
        self.assertEqual(rows[1][:2], (order.pk, 900))
        self.assertIsInstance(rows[1][2], datetime)
        self.assertIsNone(rows[1][2].tzinfo)

    def test_review_related_fields_and_literal_text(self):
        self.make_review(text="=1+1")
        self.client.force_login(self.admin)
        workbook = self.export(tables=["reviews"], fields_reviews=["product__name", "author__username", "text"])
        ws = workbook["Отзывы"]
        self.assertEqual(list(ws.values), [("Товар", "Автор", "Текст"), ("Arabica", "buyer", "=1+1")])
        self.assertEqual(ws["C2"].data_type, "s")

    def test_invalid_or_empty_report_parameters(self):
        self.client.force_login(self.admin)
        for params in (
            {}, {"tables": ["unknown"]}, {"tables": ["products"]},
            {"tables": ["products"], "fields_products": ["password"]},
            {"tables": ["products"], "fields_products": ["name", "category__secret"]},
        ):
            with self.subTest(params=params):
                self.assertEqual(self.client.get(self.url, params).status_code, 400)
