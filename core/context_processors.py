def cart_counter(request):
    """Кладёт количество позиций корзины в контекст всех шаблонов."""
    cart = request.session.get("cart", {})
    return {"cart_count": sum(cart.values()) if cart else 0}