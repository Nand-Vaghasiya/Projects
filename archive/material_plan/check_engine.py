import ast
import unittest
from pathlib import Path
from xml.etree import ElementTree
from engine import plan, format_rows, SAMPLE, LINKS


class PlanningTests(unittest.TestCase):
    def test_shared(self):
        rows = plan(SAMPLE, LINKS)
        self.assertIn('Bolt,66,12,0,60,6,4', format_rows(rows))
        self.assertEqual(rows[0]['days'], 8)

    def test_inventory_covers_demand(self):
        rows = plan(SAMPLE.replace('Kit,0','Kit,10'), LINKS)
        self.assertFalse(any(r['make'] or r['buy'] or r['days'] for r in rows))

    def test_pack_propagation(self):
        rows = plan(SAMPLE.replace('Frame,2,0,1','Frame,2,0,5'), LINKS)
        self.assertEqual(rows[1]['make'], 10)
        self.assertEqual(rows[3]['required'], 74)

    def test_independent_demand(self):
        rows = plan(SAMPLE.replace('Bolt,12,0','Bolt,12,9'), LINKS)
        self.assertEqual(rows[3]['buy'], 70)

    def test_order_invariance(self):
        head, *rest = LINKS.splitlines()
        self.assertEqual(plan(SAMPLE, LINKS), plan(SAMPLE, '\n'.join([head]+rest[::-1])))

    def test_cycles(self):
        for edge in ['Bolt,Kit,1','Frame,Frame,1']:
            with self.assertRaisesRegex(ValueError, 'cycle'):
                plan(SAMPLE, LINKS+'\n'+edge)

    def test_bad_rows(self):
        for edge in ['Kit,Frame,1','Kit,Y,1','Bolt,Paint,0','X','Kit,Bolt,-1']:
            with self.assertRaises(ValueError):
                plan(SAMPLE, LINKS+'\n'+edge)
        for row in ['Kit,1,2,3,4','a,2,2,0,1','=SUM,0,0,1,1']:
            with self.assertRaises(ValueError):
                plan(SAMPLE+'\n'+row, LINKS)

    def test_deep_chain(self):
        items = ['item,on_hand,demand,pack,lead_days']
        edges = ['parent,component,quantity']
        for i in range(2000):
            items.append(f'P{i},0,{int(i==0)},1,1')
            if i:
                edges.append(f'P{i-1},P{i},1')
        self.assertEqual(plan('\n'.join(items),'\n'.join(edges))[0]['days'], 2000)

    def test_module_files(self):
        folder = Path(__file__).parent
        manifest = ast.literal_eval((folder/'__manifest__.py').read_text())
        for f in manifest['data']:
            self.assertTrue((folder/f).is_file())
        tree = ElementTree.parse(folder/'views.xml')
        code = ast.parse((folder/'wizard.py').read_text())
        names = {n.name for n in ast.walk(code) if isinstance(n,ast.FunctionDef)}
        for button in tree.findall('.//button'):
            self.assertIn(button.get('name'),names)


if __name__ == '__main__':
    unittest.main()
