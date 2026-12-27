from datetime import datetime
from io import BytesIO

from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse
from django.shortcuts import render
from openpyxl import Workbook
from openpyxl.styles import Font

from .models import Order, Product, Review


REPORT_SCHEMA = {
    "products": {
        "model": Product,
        "label": "Товары",
        "fields": {
            "id": "ID",
            "name": "Название",
            "category__name": "Категория",
            "volume": "Объём",
            "roast": "Обжарка",
            "price": "Цена",
            "stock": "Остаток",
            "created_at": "Создан",
        },
    },
    "orders": {
        "model": Order,
        "label": "Заказы",
        "fields": {
            "id": "ID",
            "customer_name": "Клиент",
            "phone": "Телефон",
            "address": "Адрес",
            "status": "Статус",
            "total": "Сумма",
            "created_at": "Создан",
        },
    },
    "reviews": {
        "model": Review,
        "label": "Отзывы",
        "fields": {
            "id": "ID",
            "product__name": "Товар",
            "author__username": "Автор",
            "rating": "Оценка",
            "text": "Текст",
            "created_at": "Создан",
        },
    },
}


def report_error(request, message):
    """Вывод ошибки с сохранением выбранных полей."""
    schema = {
        key: {
            **cfg,
            "selected": key in request.GET.getlist("tables"),
            "selected_fields": request.GET.getlist(f"fields_{key}"),
        }
        for key, cfg in REPORT_SCHEMA.items()
    }

    return render(
        request,
        "admin_panel/report.html",
        {
            "schema": schema,
            "report_error": message,
        },
        status=400,
    )


@staff_member_required
def report_view(request):
    """Отображение формы выбора таблиц и полей."""
    return render(
        request,
        "admin_panel/report.html",
        {"schema": REPORT_SCHEMA},
    )


@staff_member_required
def report_download(request):
    """Формирование отчёта XLSX."""

    tables = request.GET.getlist("tables")

    wb = Workbook()
    wb.remove(wb.active)

    for key in dict.fromkeys(tables):
        cfg = REPORT_SCHEMA.get(key)

        if not cfg:
            return report_error(
                request,
                "Недопустимая таблица",
            )

        allowed = cfg["fields"]

        chosen = list(
            dict.fromkeys(
                request.GET.getlist(f"fields_{key}")
            )
        )

        if not chosen or any(
            field not in allowed for field in chosen
        ):
            return report_error(
                request,
                "Выберите хотя бы одно разрешённое поле для каждой таблицы",
            )

        ws = wb.create_sheet(title=cfg["label"][:31])

        ws.append([allowed[field] for field in chosen])

        for cell in ws[1]:
            cell.font = Font(bold=True)

        rows = cfg["model"].objects.values_list(*chosen)

        for row in rows:
            clean_row = []

            for value in row:
                if (
                    isinstance(value, datetime)
                    and value.tzinfo is not None
                ):
                    clean_row.append(
                        value.replace(tzinfo=None)
                    )
                else:
                    clean_row.append(value)

            ws.append(clean_row)

            # Защита текстовых данных от выполнения формул Excel.
            for cell, value in zip(
                ws[ws.max_row], clean_row
            ):
                if isinstance(value, str):
                    cell.data_type = "s"

    if not wb.sheetnames:
        return report_error(
            request,
            "Выберите хотя бы одну таблицу",
        )

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    response = HttpResponse(
        buffer.getvalue(),
        content_type=(
            "application/vnd.openxmlformats-officedocument"
            ".spreadsheetml.sheet"
        ),
    )

    response["Content-Disposition"] = (
        'attachment; filename="aroma_report.xlsx"'
    )

    return response