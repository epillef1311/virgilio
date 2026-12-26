"""Keep portfolio navigation and reproducible examples in the public package."""
import re
import unittest
from pathlib import Path
from urllib.parse import unquote

from distribution import PUBLIC, ROOT


class DocumentationTests(unittest.TestCase):
    def test_local_references(self):
        for name in PUBLIC:
            if not name.endswith('.md'):
                continue
            source = ROOT / name
            text = source.read_text(encoding='utf8')
            for url in re.findall(r'(?:\]\(|src=")([^)"]+)', text):
                if url.startswith('https://'):
                    continue
                with self.subTest(page=name, link=url):
                    path, _, anchor = unquote(url).partition('#')
                    target = (source.parent / path).resolve() if path else source
                    self.assertIn(target.relative_to(ROOT).as_posix(), PUBLIC)
                    self.assertTrue(target.is_file())
                    if anchor:
                        headings = re.findall(r'^#+ (.+)$', target.read_text(encoding='utf8'), re.M)
                        slugs = [re.sub(r'[^\w -]', '', h.lower()).replace(' ', '-') for h in headings]
                        self.assertIn(anchor, slugs)

    def test_investigations_and_threat_model(self):
        guides = [p for p in PUBLIC if p.startswith('docs/investigations/') and not p.endswith('.en.md')]
        self.assertGreaterEqual(len(guides), 4)
        for guide in guides + ['docs/threat-model.md']:
            with self.subTest(guide=guide):
                other = guide[:-3] + '.en.md'
                self.assertIn(other, PUBLIC)
                commands = []
                for path, suffix in [(guide, ''), (other, '.en')]:
                    text = (ROOT / path).read_text(encoding='utf8')
                    index = (ROOT / 'docs' / ('architecture' + suffix + '.md')).read_text(encoding='utf8')
                    self.assertIn('(' + path[5:] + ')', index)
                    self.assertIn('(' + Path(other if path == guide else guide).name + ')', text)
                    commands.append(re.findall(r'^python3 -B -m unittest -v (.+)$', text, re.M))
                self.assertEqual(commands[0], commands[1])
                self.assertTrue(commands[0])
                for command in commands[0]:
                    for name in command.split():
                        self.assertRegex(name, r'^tests\.test_\w+(\.\w+)*$')
                        loader = unittest.TestLoader()
                        suite = loader.loadTestsFromName(name)
                        self.assertEqual(loader.errors, [])
                        self.assertGreater(suite.countTestCases(), 0)
