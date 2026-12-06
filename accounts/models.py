from django.contrib.auth.models import AbstractUser
from django.db import models

from core.models import TimeStampedModel


class User(AbstractUser, TimeStampedModel):
    """Расширенный пользователь. Пароль хешируется Django автоматически."""
    ROLE_GUEST = "guest"
    ROLE_USER = "user"
    ROLE_ADMIN = "admin"

    ROLE_CHOICES = [
        (ROLE_GUEST, "Гость"),
        (ROLE_USER, "Пользователь"),
        (ROLE_ADMIN, "Администратор"),
    ]

    role = models.CharField("Роль", max_length=10, choices=ROLE_CHOICES, default=ROLE_USER)
    phone = models.CharField("Телефон", max_length=20, blank=True)

    def is_shop_admin(self) -> bool:
        return self.role == self.ROLE_ADMIN or self.is_superuser