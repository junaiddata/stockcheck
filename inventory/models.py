from django.db import models
from django.contrib.auth.models import User

FREEZONE = 'Freezone'
WAREHOUSE_NAMES = [f'WH{i}' for i in range(1, 9)]  # WH1 .. WH8


class UserWarehouse(models.Model):
    """Which warehouse a counting team belongs to (set in Django admin)."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='warehouse_assignment')
    warehouse = models.PositiveSmallIntegerField(choices=[(i, f'WH{i}') for i in range(1, 9)])

    def __str__(self):
        return f'{self.user.username} -> WH{self.warehouse}'


def location_options_for(user):
    """Location names this user may choose: staff get everything, teams get own WH + Freezone."""
    if user is not None and user.is_staff:
        return WAREHOUSE_NAMES + [FREEZONE]
    assignment = getattr(user, 'warehouse_assignment', None) if user is not None else None
    if assignment:
        return [f'WH{assignment.warehouse}', FREEZONE]
    return [FREEZONE]

class Brand(models.Model):
    name = models.CharField(max_length=100, unique=True)
    
    def __str__(self):
        return self.name

class Product(models.Model):
    # We link product to a Brand
    brand = models.ForeignKey(Brand, on_delete=models.CASCADE)
    
    # db_index=True makes searching 29,000 items fast
    item_code = models.CharField(max_length=100, unique=True, db_index=True)
    upc_code = models.CharField(max_length=100, blank=True, null=True, db_index=True)
    description = models.CharField(max_length=1000, blank=True, default='')
    
    system_stock = models.IntegerField(default=0) 
    # Inactive items are still shown & countable; they are only flagged in the UI
    is_active = models.BooleanField(default=True, db_index=True)
    def __str__(self):
        return f"{self.item_code} - {self.description}"

class StockEntry(models.Model):
    # This records every time someone hits "Add"
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='entries')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    quantity = models.IntegerField() 
    damaged_quantity = models.IntegerField(default=0)
    photo = models.ImageField(upload_to='evidence/', blank=True, null=True)
    location = models.CharField(max_length=50) # Warehouse/Shelf
    aisle = models.CharField(max_length=50, blank=True, default='')
    rack_number = models.CharField(max_length=50, blank=True, default='')
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.quantity} items for {self.product.item_code}"