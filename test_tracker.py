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
    def test_spanish_free(self):
        self.assertEqual(normalize({'priceStatus':'Gratis','lowestResalePrice':0})['price'],0)
        self.assertIsNone(normalize({'price':0,'lowestResalePrice':0})['resale'])
    def test_plus(self):
        n=normalize({'price':76,'discountInformation':{'originalPrice':95,'discounts':[{'discountCampaign':'RobloxPlusSubscription'}]}})
        self.assertEqual(n['price'],95)
        self.assertEqual(n['plus_price'],76)
    def test_sold_out(self):
        n=normalize({'price':200,'itemRestrictions':['LimitedUnique'],'unitsAvailableForConsumption':0,'hasResellers':False})
        self.assertIs(n['available'],False)
    def test_legacy_state(self):
        old={'price':95,'resale':None,'available':True,'limited':[]}
        self.assertEqual(events(old,normalize({'price':95})),[])
    def test_discount(self):
        self.assertIn('Descuento precio oficial: 50.0%',events(normalize({'price':100}),normalize({'price':50})))
if __name__=='__main__': unittest.main()

