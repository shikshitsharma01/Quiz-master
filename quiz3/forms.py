from django import forms
from .models import Category

class CategorySelectForm(forms.Form):
    category = forms.ModelChoiceField(queryset=Category.objects.all(), required=False, empty_label="All categories")
    total = forms.IntegerField(initial=10, min_value=1, max_value=100, required=False)
