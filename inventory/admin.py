from django.contrib import admin
from import_export import resources, fields
from import_export.widgets import ForeignKeyWidget, Widget
from import_export.results import RowResult


def _is_blank(value):
    """True for None, empty/whitespace text and pandas/Excel 'nan'."""
    if value is None:
        return True
    return str(value).strip().lower() in ('', 'nan', 'none')


class RequiredTextWidget(Widget):
    """Text that must be filled in (e.g. Item No.). Blank = row error."""
    def __init__(self, label):
        self.label = label

    def clean(self, value, row=None, **kwargs):
        if _is_blank(value):
            raise ValueError(f"{self.label} is required (cannot be empty).")
        return str(value).strip()


class OptionalTextWidget(Widget):
    """Text that may be empty (Description, UPC). Blank is saved as `blank_value`."""
    def __init__(self, blank_value=''):
        self.blank_value = blank_value

    def clean(self, value, row=None, **kwargs):
        if _is_blank(value):
            return self.blank_value
        return str(value).strip()


class RequiredBrandWidget(ForeignKeyWidget):
    """Manufacturer Name: required; looked up with surrounding spaces removed."""
    def clean(self, value, row=None, **kwargs):
        if _is_blank(value):
            raise ValueError("Manufacturer Name is required (cannot be empty).")
        return super().clean(str(value).strip(), row=row, **kwargs)


class YesNoWidget(Widget):
    """Excel 'Active' column: Y or N, required. Blank or any other value is a row error."""
    YES = {'y', 'yes', 'true', '1', '1.0', 'active'}
    NO = {'n', 'no', 'false', '0', '0.0', 'inactive'}

    def clean(self, value, row=None, **kwargs):
        if isinstance(value, bool):
            return value
        if _is_blank(value):
            raise ValueError("Active is required (cannot be empty). Use Y or N.")
        text = str(value).strip().lower()
        if text in self.YES:
            return True
        if text in self.NO:
            return False
        raise ValueError(f"Invalid Active value '{value}'. Use Y or N.")

    def render(self, value, obj=None, **kwargs):
        return 'Y' if value in (True, None) else 'N'

from import_export.admin import ImportExportModelAdmin
from .models import Brand, Product, StockEntry, UserWarehouse

class ProductResource(resources.ModelResource):
    # 1. Map your Excel Columns EXACTLY to Database Fields
    # Required: Item No., Manufacturer Name, Active.  Optional (may be blank): Upc Code, Item Description.
    item_code = fields.Field(attribute='item_code', column_name='Item No.', widget=RequiredTextWidget('Item No.'))
    upc_code = fields.Field(attribute='upc_code', column_name='Upc Code', widget=OptionalTextWidget(blank_value=None))
    description = fields.Field(attribute='description', column_name='Item Description', widget=OptionalTextWidget(blank_value=''))

    system_stock = fields.Field(attribute='system_stock', column_name='System Stock')

    # Required column: Y = active, N = inactive
    is_active = fields.Field(attribute='is_active', column_name='Active', widget=YesNoWidget())
    
    # 2. Handle the Brand (Manufacturer Name)
    brand = fields.Field(
        attribute='brand',
        column_name='Manufacturer Name',
        widget=RequiredBrandWidget(Brand, 'name')
    )

    class Meta:
        model = Product
        import_id_fields = ('item_code',) # Use Item No. as the unique key
        # List fields to import
        fields = ('item_code', 'upc_code', 'description', 'brand', 'system_stock', 'is_active',)
        # Check if rows exist to avoid duplicates
        skip_unchanged = True
        report_skipped = True

    REQUIRED_COLUMNS = ('Item No.', 'Manufacturer Name', 'Active')

    def before_import(self, dataset, **kwargs):
        # The file must contain the three required columns
        missing = [c for c in self.REQUIRED_COLUMNS if c not in (dataset.headers or [])]
        if missing:
            raise ValueError("Missing required column(s): " + ", ".join(missing))
        super().before_import(dataset, **kwargs)

    def import_row(self, row, instance_loader, **kwargs):
        # Completely empty Excel rows are skipped (row numbering is kept) instead of reported as errors
        if all(_is_blank(v) for v in row.values()):
            result = self.get_row_result_class()()
            result.import_type = RowResult.IMPORT_TYPE_SKIP
            return result
        return super().import_row(row, instance_loader, **kwargs)

    # 3. THE MAGIC FIX: Create Brand automatically if it doesn't exist
    def before_import_row(self, row, **kwargs):
        brand_name = row.get('Manufacturer Name')
        if not _is_blank(brand_name):
            # This creates the Brand in the DB if it's missing
            Brand.objects.get_or_create(name=str(brand_name).strip())

@admin.register(Product)
class ProductAdmin(ImportExportModelAdmin):
    resource_class = ProductResource
    list_display = ('item_code', 'description', 'brand', 'upc_code', 'system_stock', 'is_active')
    search_fields = ('item_code', 'description', 'brand__name')
    list_filter = ('is_active', 'brand')

# Register the other models normally
admin.site.register(Brand)
admin.site.register(StockEntry)


@admin.register(UserWarehouse)
class UserWarehouseAdmin(admin.ModelAdmin):
    list_display = ('user', 'warehouse')
    list_filter = ('warehouse',)
    search_fields = ('user__username',)
