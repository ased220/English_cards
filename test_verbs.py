import json
import shutil
import tempfile
import unittest
from pathlib import Path
import verbs as app


class CardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.directory = self.folder / 'cards'
        shutil.copytree(app.BASE / 'cards', self.directory)
        self.save = self.folder / 'progress.json'
        self.path = self.directory / 'A1.json'
        self.words = json.loads(self.path.read_text(encoding='utf-8'))
        app.load_cards(self.directory)

    def update(self):
        self.path.write_text(json.dumps(self.words), encoding='utf-8')
        app.load_cards(self.directory)

    def test_data(self):
        self.assertTrue({'A1', 'A2', 'B1'} <= app.WORDS.keys())
        for verb in app.VERBS:
            self.assertEqual(len(app.EXAMPLES[verb[0]]), 3)
            self.assertEqual(len(app.IPA[verb[0]]), 3)
            self.assertTrue(app.correct(verb, *verb[1:3]))

    def test_progress(self):
        store = app.Progress(self.save)
        state = store.data['A1']
        order = state['order'].copy()
        state.update(started=True, known=order[:2])
        state['sessions']['1'] = dict(pending=order[3:10]+order[2:3], back=True, review=False)
        store.save()
        self.words[0]['translation'] = 'проверка'
        self.update()
        self.assertEqual(app.Progress(self.save).data, store.data)
        self.assertEqual(app.WORDS['A1'][0][2], 'проверка')
        self.words.append(dict(word='sample-word',ipa='/test/',translation='пример'))
        self.update()
        updated = app.Progress(self.save).data['A1']
        self.assertEqual(updated['order'], order+['sample-word'])
        self.assertEqual(updated['sessions'], state['sessions'])

    def test_bad_data(self):
        self.words.append(self.words[0])
        with self.assertRaises(ValueError):
            self.update()
        self.words.pop()
        self.words[0]['ipa'] = ''
        with self.assertRaises(ValueError):
            self.update()

    def test_no_progress_loss(self):
        app.Progress(self.save)
        before = self.save.read_bytes()
        self.words.pop()
        self.update()
        with self.assertRaises(ValueError):
            app.Progress(self.save)
        self.assertEqual(before,self.save.read_bytes())

    def test_dynamic_list(self):
        store = app.Progress(self.save)
        old = store.data["A1"]
        for name, text in {
            'На кухне.txt': 'cup;/kʌp/;чашка\nspoon;ложка',
            'Food.csv': 'word,ipa,translation\nbread,/bred/,хлеб',
            'food.tsv': 'salt\tсоль',
            'Bad.json': '{',
            'Other.bin': 'ignored',
            'One.JSON': json.dumps(self.words[:1]),
        }.items():
            (self.directory/name).write_text(text,encoding='utf-8-sig')
        app.load_cards(self.directory,tolerant=True)
        store = app.Progress(self.save,tolerant=True)
        self.assertEqual(set(app.FILES.values()), {p.name for p in self.directory.iterdir() if p.is_file()})
        self.assertEqual(store.data["A1"],old)
        self.assertEqual(app.WORDS['file/На кухне.txt'][1],('spoon','','ложка'))
        self.assertEqual(app.WORDS['file/Food.csv'][0][0],'bread')
        self.assertEqual(store.data["One"]["part_size"],1)
        self.assertIn('Bad',app.ISSUES)
        self.assertIn('file/Other.bin',app.ISSUES)

    def test_refresh_and_resume(self):
        from unittest.mock import MagicMock,patch
        root = MagicMock()
        root.winfo_screenwidth.return_value=1200
        root.winfo_screenheight.return_value=880
        with patch.object(app.tk,"Canvas"),patch.object(app.tk,"Entry"):
            t=app.Trainer(root,app.Progress(self.save))
            t.canvas.winfo_width.return_value=1000
            t.canvas.winfo_height.return_value=800
            t.canvas.bbox.return_value=(0,0,80,24)
            t.levels()
            for i in range(11):
                (self.directory/f"Pack{i}.json").write_text(json.dumps(self.words[:2]))
            t.refresh()
            found=[]
            for page in range((len(app.FILES)+4)//5):
                found.extend(t.page_items())
                t.move_page(1)
            self.assertEqual(found,list(app.FILES))
            t.choose_level('Pack4')
            t.inputs[0].get.return_value='2'
            t.apply_size()
            t.know()
            queue=t.pending.copy()
            t.levels()
            path=self.directory/'Pack4.json'
            content=path.read_bytes()
            path.unlink()
            t.refresh()
            self.assertNotIn('Pack4',app.FILES)
            path.write_bytes(content)
            t.refresh()
            t.choose_level('Pack4')
            t.load_part()
            self.assertEqual(t.pending,queue)
            t.levels()
            verbs=json.loads((self.directory/'irregular_verbs.json').read_bytes())
            (self.directory/'Verbs2.json').write_text(json.dumps(verbs[:2]))
            t.refresh()
            t.choose_level('Verbs2')
            t.apply_size()
            t.start(True)
            self.assertEqual(len(t.questions),2)
