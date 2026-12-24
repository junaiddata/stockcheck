from io import BytesIO

import openpyxl
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Brand, Product, StockEntry


class ProductSearchTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('team', password='x')
        self.client.force_login(self.user)
        self.italy = Brand.objects.create(name='ARISTON - ITALY')
        self.china = Brand.objects.create(name='ARISTON - CHINA')
        self.a = Product.objects.create(brand=self.italy, item_code='IT-1', description='Heater', upc_code='111')
        self.b = Product.objects.create(brand=self.china, item_code='CN-1', description='Heater', upc_code='222')

    def search(self, **params):
        return self.client.get(reverse('product_search'), params)

    def codes(self, response):
        return [p.item_code for p in response.context['products']]

    def test_brand_page_offers_search_all(self):
        response = self.client.get(reverse('brand_select'))
        self.assertContains(response, reverse('product_search') + '?all=1')

    def test_no_brand_and_no_all_still_redirects(self):
        self.assertRedirects(self.search(q='111'), reverse('brand_select'))

    def test_search_all_finds_every_brand(self):
        response = self.search(all='1', q='Heater')
        self.assertEqual(sorted(self.codes(response)), ['CN-1', 'IT-1'])
        self.assertContains(response, 'name="all" value="1"')
        self.assertContains(response, 'ARISTON - CHINA')

    def test_selected_brand_still_limits_results(self):
        response = self.search(brands=self.italy.id, q='Heater')
        self.assertEqual(self.codes(response), ['IT-1'])
        self.assertFalse(response.context['found_in_other_brands'])

    def test_wrong_brand_falls_back_to_other_brands(self):
        response = self.search(brands=self.italy.id, q='222')
        self.assertEqual(self.codes(response), ['CN-1'])
        self.assertContains(response, 'Not found in your selected brands')

    def test_unknown_item_shows_message(self):
        for params in ({'all': '1'}, {'brands': self.italy.id}):
            response = self.search(q='nothing', **params)
            self.assertContains(response, 'No item found')
            self.assertNotContains(response, 'Ready')

    def test_empty_search_shows_ready(self):
        response = self.search(all='1')
        self.assertContains(response, 'Ready')
        self.assertNotContains(response, 'No item found')

    def test_counts_are_per_user(self):
        other = User.objects.create_user('other', password='x')
        StockEntry.objects.create(product=self.a, user=self.user, quantity=3, location='Freezone')
        StockEntry.objects.create(product=self.a, user=other, quantity=9, location='Freezone')
        response = self.search(all='1', q='111')
        self.assertEqual(response.context['products'][0].user_total, 3)

    def test_saving_a_count_returns_to_search(self):
        back = reverse('product_search') + '?all=1&q=222'
        response = self.client.post(
            reverse('product_detail', args=[self.b.id]),
            {'location': 'Freezone', 'quantity': 2, 'damaged_quantity': 0, 'next': back},
        )
        self.assertRedirects(response, back)

    def test_words_match_in_any_order(self):
        Product.objects.create(brand=self.italy, item_code='PL-1', description='PVC WHITE MALE PLUG 1/2')
        for query in ('pvc white plug', 'plug  WHITE pvc ', 'PL-1 male'):
            self.assertEqual(self.codes(self.search(all='1', q=query)), ['PL-1'], query)
        self.assertEqual(self.codes(self.search(all='1', q='pvc black plug')), [])

    def test_blank_query_lists_nothing(self):
        self.assertEqual(self.codes(self.search(all='1', q='   ')), [])

    def test_report_and_export_use_word_search(self):
        Product.objects.create(brand=self.italy, item_code='PL-1', description='PVC WHITE MALE PLUG')
        self.user.is_staff = True
        self.user.save()
        report = self.client.get(reverse('master_report'), {'q': 'plug pvc'})
        self.assertEqual([row['code'] for row in report.context['data']], ['PL-1'])
        export = self.client.get(reverse('export_report'), {'q': 'plug pvc'})
        sheet = openpyxl.load_workbook(BytesIO(export.content)).active
        self.assertEqual([row[0] for row in sheet.iter_rows(min_row=2, values_only=True)], ['PL-1'])
