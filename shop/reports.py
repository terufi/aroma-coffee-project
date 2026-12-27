from datetime import datetime
from io import BytesIO
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse
from django.shortcuts import render
from openpyxl import Workbook
from openpyxl.styles import Font
from .models import Order, Product, Review

# Белый список: какие модели и поля разрешено выгружать (защита от SQL-инъекций)
REPORT_SCHEMA = {
    "products": {
        "model": Product,
        "label": "Товары",
        "fields": {
            "id": "ID", "name": "Название", "category__name": "Категория",
            "volume": "Объём", "roast": "Обжарка", "price": "Цена",
            "stock": "Остаток", "created_at": "Создан"
        },
    },
    "orders": {
        "model": Order,
        "label": "Заказы",
        "fields": {
            "id": "ID", "customer_name": "Клиент", "phone": "Телефон",
            "address": "Адрес", "status": "Статус", "total": "Сумма",
            "created_at": "Создан"
        },
    },
    "reviews": {
        "model": Review,
        "label": "Отзывы",
        "fields": {
            "id": "ID", "product__name": "Товар", "author__username": "Автор",
            "rating": "Оценка", "text": "Текст", "created_at": "Создан"
        },
    },
}

@staff_member_required
def report_view(request):
    """Форма выбора таблиц и полей отчёта."""
    return render(request, "admin_panel/report.html", {"schema": REPORT_SCHEMA})

@staff_member_required
def report_download(request):
    """Генерация xlsx по выбранным таблицам/полям."""
    tables = request.GET.getlist("tables")
    wb = Workbook()
    wb.remove(wb.active)

    for key in dict.fromkeys(tables):
        cfg = REPORT_SCHEMA.get(key)
        if not cfg:
            return HttpResponse("Недопустимая таблица", status=400)
        allowed = cfg["fields"]
        chosen = list(dict.fromkeys(request.GET.getlist(f"fields_{key}")))
        if not chosen or any(field not in allowed for field in chosen):
            return HttpResponse("Выберите разрешённые поля для каждой таблицы", status=400)
        ws = wb.create_sheet(title=cfg["label"][:31])
        ws.append([allowed[f] for f in chosen])
        for cell in ws[1]:
            cell.font = Font(bold=True)
        
        rows = cfg["model"].objects.values_list(*chosen)
        for row in rows:
            # ИСПРАВЛЕНИЕ: Убираем часовой пояс из дат, так как Excel его не понимает
            clean_row = []
            for val in row:
                if isinstance(val, datetime) and val.tzinfo is not None:
                    clean_row.append(val.replace(tzinfo=None))
                else:
                    clean_row.append(val)
            ws.append(clean_row)
            # Текст, начинающийся с "=", не должен выполняться как формула Excel.
            for cell, value in zip(ws[ws.max_row], clean_row):
                if isinstance(value, str):
                    cell.data_type = "s"

    if not wb.sheetnames:
        return HttpResponse("Не выбрано ни одной таблицы", status=400)

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="aroma_report.xlsx"'
    return response