from io import BytesIO
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse
from django.shortcuts import render
from openpyxl import Workbook
from openpyxl.styles import Font
from .models import Category, Order, OrderItem, Product, Review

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

    for key in tables:
        cfg = REPORT_SCHEMA.get(key)
        if not cfg:
            continue
        allowed = cfg["fields"]
        chosen = [f for f in request.GET.getlist(f"fields_{key}") if f in allowed] or list(allowed)
        ws = wb.create_sheet(title=cfg["label"][:31])
        ws.append([allowed[f] for f in chosen])
        for cell in ws[1]:
            cell.font = Font(bold=True)
        
        rows = cfg["model"].objects.values_list(*chosen)
        for row in rows:
            # ИСПРАВЛЕНИЕ: Убираем часовой пояс из дат, так как Excel его не понимает
            clean_row = []
            for val in row:
                if hasattr(val, "tzinfo") and val.tzinfo is not None:
                    clean_row.append(val.replace(tzinfo=None))
                else:
                    clean_row.append(val)
            ws.append(clean_row)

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