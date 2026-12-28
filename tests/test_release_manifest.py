"""CI must run these portability checks without Playwright or Pillow."""
import ast
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]


def assignment(tree,name):
    return next(node.value for node in tree.body if isinstance(node,ast.Assign)
                and any(isinstance(target,ast.Name) and target.id==name for target in node.targets))


class ReleaseManifestTests(unittest.TestCase):
    def manifest(self):
        tree=ast.parse((ROOT/'scripts/verify.py').read_text(encoding='utf-8'))
        return tuple(ast.literal_eval(assignment(tree,'BROWSER_CHECKS')))

    def test_browser_manifest_references_existing_scripts_once(self):
        entries=self.manifest()
        self.assertEqual(len(entries),len(set(entries)))
        self.assertTrue(all((ROOT/'tests'/name).is_file() for name in entries))
        # The runner is deliberately curated. Standalone helper scripts may
        # exist outside it; only its own contract and critical routes matter.
        self.assertTrue({'browser_flow.py','practice_edition2_browser.py','casebook_edition3_browser.py',
                         'contract_edge_probe.py','contract_edge_year_probe.py','weekly_action_bridge_browser.py'}<=set(entries))
        tree=ast.parse((ROOT/'scripts/verify.py').read_text(encoding='utf-8'))
        no_checkout=assignment(tree,'NO_CHECKOUT')
        self.assertTrue(set(ast.literal_eval(no_checkout.args[0]))<=set(entries))

    def test_chromium_path_is_optional_for_every_runner(self):
        for name in self.manifest():
            with self.subTest(script=name):
                tree=ast.parse((ROOT/'tests'/name).read_text(encoding='utf-8'))
                definitions=[node for node in ast.walk(tree) if isinstance(node,ast.Call)
                    and isinstance(node.func,ast.Attribute) and node.func.attr=='add_argument'
                    and node.args and isinstance(node.args[0],ast.Constant) and node.args[0].value=='--chromium']
                self.assertEqual(len(definitions),1)
                options={item.arg:item.value for item in definitions[0].keywords}
                self.assertIsNone(ast.literal_eval(options['default']) if 'default' in options else None)
                self.assertFalse(ast.literal_eval(options['required']) if 'required' in options else False)
