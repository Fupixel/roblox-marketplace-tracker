import unittest
from tracker import normalize, events
class TestTracker(unittest.TestCase):
    def test_free(self):
        n=normalize({'priceStatus':'Free'}); self.assertEqual(n['price'],0); self.assertIn('Gratis',events(None,n))
    def test_return(self):
        self.assertIn('De nuevo disponible',events(normalize({'priceStatus':'OffSale'}),normalize({'price':50})))
    def test_price(self):
        self.assertIn('Precio oficial: 50 → 20 Robux',events(normalize({'price':50}),normalize({'price':20})))
    def test_limited(self):
        self.assertIn('LimitedUnique',events(None,normalize({'price':100,'itemRestrictions':['LimitedUnique']})))
    def test_duplicate(self):
        n=normalize({'price':100}); self.assertEqual(events(n,n),[])
if __name__=='__main__': unittest.main()
