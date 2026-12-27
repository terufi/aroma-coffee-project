from django import forms

from .models import Review


class CartAddForm(forms.Form):
    qty = forms.IntegerField(label="Количество", min_value=1, initial=1)


class CheckoutForm(forms.Form):
    name = forms.CharField(label="Имя", max_length=120)
    phone = forms.CharField(label="Телефон", max_length=20)
    address = forms.CharField(label="Адрес доставки", max_length=255)


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ("rating", "text")
        widgets = {
            "rating": forms.Select(choices=[(n, n) for n in range(5, 0, -1)]),
            "text": forms.Textarea(attrs={"rows": 3, "placeholder": "Ваш отзыв..."}),
        }
