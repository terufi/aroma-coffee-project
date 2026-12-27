from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import CartAddForm, CheckoutForm, ReviewForm
from .models import Category, Order, OrderItem, Product


def product_list(request):
    """Каталог с поиском, фильтром и сортировкой."""
    # Категории извлекаются вместе с товарами: без N+1 запросов.
    products = Product.objects.select_related("category")
    q = request.GET.get("q", "")
    category_id = request.GET.get("category", "")
    roast = request.GET.get("roast", "")
    sort = request.GET.get("sort", "name")
    if q:
        products = products.filter(Q(name__icontains=q) | Q(description__icontains=q))
    if category_id:
        try:
            category = int(category_id)
            if not 0 < category <= 9223372036854775807:
                raise ValueError
            products = products.filter(category_id=category)
        except (ValueError, OverflowError):
            products = products.none()
    if roast:
        products = products.filter(roast=roast)
    sort = sort if sort in ("name", "price", "-price", "-created_at") else "name"
    return render(request, "shop/product_list.html", {
        "products": products.order_by(sort),
        "categories": Category.objects.all(),
        "current_q": q,
        "current_category": category_id,
        "current_roast": roast,
        "current_sort": sort,
    })


def product_detail(request, slug):
    """Карточка товара с отзывами."""
    product = get_object_or_404(Product.objects.select_related("category"), slug=slug)
    reviews = product.reviews.select_related("author").order_by("-created_at")
    form = ReviewForm()
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.product = product
            review.author = request.user
            review.save()
            messages.success(request, "Ваш отзыв добавлен!")
            return redirect("shop:product_detail", slug=slug)
    return render(request, "shop/product_detail.html", {
        "product": product, "reviews": reviews, "review_form": form,
    })


def _cart_error(request, message):
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": False, "error": message}, status=400)
    messages.error(request, message)
    return redirect("shop:product_list")


@require_POST
def cart_add(request, product_id):
    """Добавление товара в корзину, включая AJAX-запросы."""
    product = get_object_or_404(Product, id=product_id)
    form = CartAddForm(request.POST)
    if not form.is_valid():
        return _cart_error(request, "Укажите целое положительное количество.")
    qty = form.cleaned_data["qty"]
    cart = request.session.get("cart", {})
    current_qty = cart.get(str(product_id), 0)
    if current_qty + qty > product.stock:
        return _cart_error(request, f"Доступно только {product.stock} шт.")
    cart[str(product_id)] = current_qty + qty
    request.session["cart"] = cart
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "count": sum(cart.values())})
    return redirect("shop:cart")


def cart_view(request):
    cart = request.session.get("cart", {})
    items = []
    total = Decimal("0.00")
    for product in Product.objects.filter(id__in=cart.keys()):
        qty = cart[str(product.id)]
        line_total = product.price * qty
        total += line_total
        items.append({"product": product, "qty": qty, "line_total": line_total})
    return render(request, "shop/cart.html", {
        "items": items, "total": total,
        "checkout_form": CheckoutForm(initial={
            "name": request.user.username if request.user.is_authenticated else "",
            "phone": request.user.phone if request.user.is_authenticated else "",
        }),
    })


@require_POST
def cart_remove(request, product_id):
    cart = request.session.get("cart", {})
    cart.pop(str(product_id), None)
    request.session["cart"] = cart
    return redirect("shop:cart")


@transaction.atomic
def checkout(request):
    """Оформление заказа доступно гостям и пользователям."""
    if request.method != "POST":
        return redirect("shop:cart")
    cart = request.session.get("cart", {})
    if not cart:
        messages.error(request, "Корзина пуста")
        return redirect("shop:cart")
    form = CheckoutForm(request.POST)
    if not form.is_valid():
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, f"{form.fields[field].label}: {error}")
        return redirect("shop:cart")

    # Блокируем товары и проверяем все остатки до создания заказа.
    products = {
        p.id: p for p in Product.objects.select_for_update().filter(id__in=cart.keys()).order_by("pk")
    }
    for pid, qty in cart.items():
        product = products.get(int(pid))
        if not isinstance(qty, int) or qty <= 0 or not product or qty > product.stock:
            messages.error(request, f"Товара «{product.name if product else pid}» недостаточно на складе")
            return redirect("shop:cart")

    order = Order.objects.create(
        user=request.user if request.user.is_authenticated else None,
        customer_name=form.cleaned_data["name"],
        phone=form.cleaned_data["phone"],
        address=form.cleaned_data["address"],
        total=sum(products[int(pid)].price * qty for pid, qty in cart.items()),
    )
    for pid, qty in cart.items():
        product = products[int(pid)]
        OrderItem.objects.create(
            order=order, product=product, quantity=qty, price_at_moment=product.price,
        )
        product.stock -= qty
        product.save()
    request.session["cart"] = {}
    messages.success(request, f"Заказ №{order.id} успешно оформлен!")
    return redirect("shop:product_list")
