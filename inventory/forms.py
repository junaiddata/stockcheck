from django import forms
from .models import StockEntry, location_options_for

class StockEntryForm(forms.ModelForm):
    location = forms.ChoiceField(
        choices=[],
        widget=forms.Select(attrs={'class': 'form-select form-select-lg'}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        options = location_options_for(user)
        self.fields['location'].choices = [('', 'Select location')] + [(o, o) for o in options]
        # Only pre-select the remembered location if this user is still allowed to use it
        if self.initial.get('location') not in options:
            self.initial.pop('location', None)

    class Meta:
        model = StockEntry
        fields = ['quantity', 'location', 'aisle', 'rack_number', 'damaged_quantity', 'photo']
        widgets = {
            'aisle': forms.TextInput(attrs={'class': 'form-control form-control-lg', 'placeholder': 'Aisle'}),
            'rack_number': forms.TextInput(attrs={'class': 'form-control form-control-lg', 'placeholder': 'Rack No.'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control form-control-lg', 'placeholder': 'Qty'}),
            'damaged_quantity': forms.NumberInput(attrs={
                'class': 'form-control form-control-lg border-danger text-danger', 
                'placeholder': 'Damaged'
            }),
            'photo': forms.FileInput(attrs={
                'class': 'form-control', 
                'accept': 'image/*',
                'capture': 'environment' 
            }),
        }