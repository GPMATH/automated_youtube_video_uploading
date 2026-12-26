import unittest
from graphics import validate_graphics,render_events,add_style
class GraphicsTest(unittest.TestCase):
    def setUp(self):self.url="https://example.org/study"
    def test_comparison(self):
        g={"start":0,"end":5,"kind":"comparison","heading":"Brooding duration","lines":["Cold site","Warm site"],"source_ref":self.url,"values":[53,21.6],"unit":"months"}
        self.assertEqual(validate_graphics([g],8,self.url),[g])
        s=render_events([g],720,1280,"data_story")
        self.assertIn("53 months",s);self.assertIn("21.6 months",s);self.assertIn("\\p1",s)
    def test_wrong_source_and_nan(self):
        g={"start":0,"end":5,"kind":"comparison","heading":"Test","lines":["A","B"],"source_ref":self.url,"values":[0,float("nan")],"unit":"m"}
        with self.assertRaises(ValueError):validate_graphics([g],8,self.url)
        g["values"]=[1,2]
        with self.assertRaises(ValueError):validate_graphics([g],8,"no citation")
    def test_overlap_and_injection(self):
        g={"start":0,"end":5,"kind":"context","heading":"{\\pos(0,0)}","lines":["a"],"source_ref":self.url}
        validate_graphics([g],8,self.url);self.assertNotIn("{\\pos(0,0)}",render_events([g],720,1280))
        with self.assertRaises(ValueError):validate_graphics([g,g],8,self.url)
    def test_callout(self):
        g={"start":0,"end":3,"kind":"callout","heading":"Egg cluster","lines":["Look at the pale shapes"],"source_ref":self.url,"point":[.6,.5]}
        validate_graphics([g],5,self.url)
        self.assertIn("\\p1",render_events([g],1920,1080))
        g["point"]=[.4,.95]
        with self.assertRaises(ValueError):validate_graphics([g],5,self.url)
    def test_style(self):self.assertIn("Style: Graphic",add_style("[Events]"))
if __name__=="__main__":unittest.main()
