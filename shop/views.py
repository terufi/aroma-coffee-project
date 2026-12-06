from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction
from django.db.models import Q
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse

from .models import Product, Order, OrderItem, Category, Review

def product_list(request):
    """Каталог с поиском, фильтром и сортировкой."""
    products = Product.objects.all()
    
    # Получаем параметры из GET-запроса
    q = request.GET.get('q', '')
    category_id = request.GET.get('category', '')
    roast = request.GET.get('roast', '')
    sort = request.GET.get('sort', 'name')

    # Поиск
    if q:
        products = products.filter(Q(name__icontains=q) | Q(description__icontains=q))
    # Фильтр по категории
    if category_id:
        products = products.filter(category_id=category_id)
    # Фильтр по обжарке
    if roast:
        products = products.filter(roast=roast)
    
    # Сортировка
    if sort == 'price':
        products = products.order_by('price')
    elif sort == '-price':
        products = products.order_by('-price')
    elif sort == '-created_at':
        products = products.order_by('-created_at')
    else:
        products = products.order_by('name')

    categories = Category.objects.all()
    context = {
        'products': products,
        'categories': categories,
        'current_q': q,
        'current_category': category_id,
        'current_roast': roast,
        'current_sort': sort,
    }
    return render(request, 'shop/product_list.html', context)

def product_detail(request, slug):
    """Карточка товара с отзывами."""
    product = get_object_or_404(Product, slug=slug)
    reviews = product.reviews.all().order_by('-created_at')
    
    if request.method == 'POST' and request.user.is_authenticated:
        rating = request.POST.get('rating')
        text = request.POST.get('text')
        if rating and text:
            Review.objects.create(
                product=product,
                author=request.user,
                rating=rating,
                text=text
            )
            messages.success(request, "Ваш отзыв добавлен!")
            return redirect('shop:product_detail', slug=slug)
            
    return render(request, 'shop/product_detail.html', {'product': product, 'reviews': reviews})

def cart_add(request, product_id):
    """Добавление в корзину через AJAX или обычной формой."""
    product = get_object_or_404(Product, id=product_id)
    qty = int(request.POST.get('qty', 1))
    cart = request.session.get('cart', {})
    
    current_qty = cart.get(str(product_id), 0)
    if current_qty + qty > product.stock:
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'ok': False, 'error': f'Доступно только {product.stock} шт.'}, status=400)
        messages.error(request, f'Доступно только {product.stock} шт.')
        return redirect(request.META.get('HTTP_REFERER', 'shop:product_list'))
        
    cart[str(product_id)] = current_qty + qty
    request.session['cart'] = cart
    
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'count': sum(cart.values())})
    return redirect(request.META.get('HTTP_REFERER', 'shop:product_list'))

def cart_view(request):
    """Просмотр корзины."""
    cart = request.session.get('cart', {})
    items = []
    total = Decimal('0.00')
    
    if cart:
        products = Product.objects.filter(id__in=cart.keys())
        for p in products:
            qty = cart[str(p.id)]
            line_total = p.price * qty
            total += line_total
            items.append({'product': p, 'qty': qty, 'line_total': line_total})
            
    return render(request, 'shop/cart.html', {'items': items, 'total': total})

def cart_remove(request, product_id):
    """Удаление из корзины."""
    cart = request.session.get('cart', {})
    cart.pop(str(product_id), None)
    request.session['cart'] = cart
    return redirect('shop:cart')

@transaction.atomic
def checkout(request):
    """Оформление заказа (доступно гостям и авторизованным)."""
    if request.method != 'POST':
        return redirect('shop:cart')
        
    cart = request.session.get('cart', {})
    if not cart:
        messages.error(request, 'Корзина пуста')
        return redirect('shop:cart')

    name = request.POST.get('name', '').strip()
    phone = request.POST.get('phone', '').strip()
    address = request.POST.get('address', '').strip()
    
    if not (name and phone and address):
        messages.error(request, 'Заполните все поля формы')
        return redirect('shop:cart')

    # Блокируем товары на время транзакции
    products = {p.id: p for p in Product.objects.select_for_update().filter(id__in=cart.keys())}
    
    for pid, qty in cart.items():
        p = products.get(int(pid))
        if not p or qty > p.stock:
            messages.error(request, f'Товара «{p.name if p else pid}» недостаточно на складе')
            return redirect('shop:cart')

    # Создаем заказ
    order = Order.objects.create(
        user=request.user if request.user.is_authenticated else None,
        customer_name=name,
        phone=phone,
        address=address,
        total=sum(products[int(pid)].price * qty for pid, qty in cart.items())
    )
    
    # Переносим товары в заказ и списываем со склада
    for pid, qty in cart.items():
        p = products[int(pid)]
        OrderItem.objects.create(
            order=order,
            product=p,
            quantity=qty,
            price_at_moment=p.price
        )
        p.stock -= qty
        p.save()

    request.session['cart'] = {}
    messages.success(request, f'Заказ №{order.id} успешно оформлен!')
    return redirect('shop:product_list')