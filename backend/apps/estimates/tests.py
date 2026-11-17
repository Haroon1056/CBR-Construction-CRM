from decimal import Decimal
from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError
from .serializers import EstimateItemSerializer, money

class EstimateArithmeticTests(SimpleTestCase):
    def test_money_rounding(self):
        self.assertEqual(money(Decimal('8.235')), Decimal('8.24'))

    def test_reject_zero_quantity(self):
        serializer = EstimateItemSerializer(data={
            'category':'materials','description':'Shingles',
            'brand':'', 'unit':'bundle','quantity':'0',
            'unit_price':'25','sort_order':0
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn('quantity',serializer.errors)

    def test_reject_negative_price(self):
        serializer = EstimateItemSerializer(data={
            'category':'materials','description':'Shingles',
            'brand':'', 'unit':'bundle','quantity':'2',
            'unit_price':'-5','sort_order':0
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn('unit_price',serializer.errors)
