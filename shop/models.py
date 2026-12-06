from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models

from core.models import TimeStampedModel


class Category(TimeStampedModel):
    """Категория кофе."""
    name = models.CharField("Название", max_length=80, unique=True)
    slug = models.SlugField("Слаг", max_length=80, unique=True)

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(TimeStampedModel):
    """Товар, связан с Category."""
    ROAST_CHOICES = [
        ("light", "Светлая"),
        ("medium", "Средняя"),
        ("dark", "Тёмная"),
    ]

    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField("Название", max_length=120)
    slug = models.SlugField("Слаг", max_length=120, unique=True)
    volume = models.CharField("Объём/вес", max_length=20)
    roast = models.CharField("Обжарка", max_length=10, choices=ROAST_CHOICES)
    price = models.DecimalField("Цена, ₽", max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField("В наличии", default=0)
    description = models.TextField("Описание", blank=True)

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товары"
        ordering = ["name"]
        indexes = [models.Index(fields=["name"]), models.Index(fields=["price"])]

    def __str__(self):
        return self.name


class Order(TimeStampedModel):
    """Заказ, связан с User (nullable для гостя)."""
    STATUS_NEW = "new"
    STATUS_DONE = "done"
    STATUS_CHOICES = [(STATUS_NEW, "Новый"), (STATUS_DONE, "Выполнен")]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="orders",
    )
    customer_name = models.CharField("Имя", max_length=120)
    phone = models.CharField("Телефон", max_length=20)
    address = models.CharField("Адрес", max_length=255)
    status = models.CharField("Статус", max_length=10, choices=STATUS_CHOICES, default=STATUS_NEW)
    total = models.DecimalField("Сумма, ₽", max_digits=12, decimal_places=2, default=0)

    class Meta:
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"
        ordering = ["-created_at"]


class OrderItem(TimeStampedModel):
    """Позиция заказа: Order ↔ Product."""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="order_items")
    quantity = models.PositiveIntegerField("Количество", validators=[MinValueValidator(1)])
    price_at_moment = models.DecimalField("Цена на момент заказа", max_digits=10, decimal_places=2)

    def line_total(self):
        return self.price_at_moment * self.quantity


class Review(TimeStampedModel):
    """Отзывы по товарам."""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(
        "Оценка", validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    text = models.TextField("Текст", max_length=1000)

    class Meta:
        verbose_name = "Отзыв"
        verbose_name_plural = "Отзывы"
        ordering = ["-created_at"]