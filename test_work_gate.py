import tempfile, unittest
from pathlib import Path
import work_gate as g
class Tests(unittest.TestCase):
    def test_claim_release(self):
        with tempfile.TemporaryDirectory() as t:
            c=g.db(Path(t)/"test.sqlite")
            p={"capabilities":{"x":{"owner":"a","depends":[],"state":"planned"}}}
            self.assertFalse(g.claim(c,p,"x","a","one")["reused"])
            self.assertTrue(g.claim(c,p,"x","a","one")["reused"])
            with self.assertRaises(ValueError): g.claim(c,p,"x","a","two")
            g.release(c,"x","a","one")
            self.assertFalse(g.claim(c,p,"x","a","two")["reused"])
            c.close()
    def test_dependency(self):
        p={"capabilities":{"x":{"owner":"a","depends":["y"],"state":"planned"},"y":{"owner":"b","depends":[],"state":"planned"}}}
        self.assertEqual(g.audit(p)["blocked"],["x"])
    def test_cycle(self):
        p={"capabilities":{"x":{"depends":["x"],"state":"planned"}}}
        self.assertFalse(g.audit(p)["ok"])
