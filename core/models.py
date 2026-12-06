from django.db import models


class TimeStampedModel(models.Model):
    """Абстрактная база: created_at / updated_at во всех моделях."""
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        abstract = True