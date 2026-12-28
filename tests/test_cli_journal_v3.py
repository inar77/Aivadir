"""Exercise the terminal program through its actual stdin and files; synthetic selections."""
import contextlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import assess_cli
from assessment import BANK_VERSION, METHOD_VERSION, questionnaire
from assessment_catalog import CAPABILITIES, SAMPLES
from journal_v3 import parse_local_journal

ROOT=Path(__file__).resolve().parents[1]


def inputs(selected=True):
    # 5 profile questions, 3 voluntary form questions, then evidence. The CLI
    # displays choices 1..n; C is the answer the synthetic learner volunteers.
    sequence = [''] * (8 + len(CAPABILITIES))
    sequence += ['3' if selected and key=='limits' else '' for key in SAMPLES]
    return '\n'.join([*sequence, '1' if selected else ''])+'\n'


def run_cli(*args, stdin=''):
    return subprocess.run([sys.executable,'-m','assess_cli',*map(str,args)], cwd=ROOT, input=stdin,
                          capture_output=True,text=True,timeout=10,check=False)


class CliJournalV3Test(unittest.TestCase):
    def test_explicit_versioned_export_keeps_answers_plan_and_no_implicit_history(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'own.json'; result=run_cli('--save-v3',path,stdin=inputs())
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('Wyniki · 1 z',result.stdout)
            self.assertIn('nie jest szyfrowany',result.stdout)
            parsed=parse_local_journal(path.read_bytes()); self.assertEqual(parsed.draft_status,'ready');doc=parsed.journal
            self.assertEqual((doc.assessment_draft.bank_version,doc.assessment_draft.method_version),(BANK_VERSION,METHOD_VERSION))
            self.assertEqual(doc.assessment_draft.answers.samples['limits'],2)
            self.assertEqual([x for x in doc.assessment_draft.answers.samples.values() if x is not None],[2])
            self.assertEqual(set(doc.entries),{'quality'});self.assertEqual(doc.detached_drafts,[])
            self.assertIsNone(doc.history.active_attempt_id);self.assertEqual(doc.history.attempts,[])
            if os.name=='posix': self.assertEqual(stat.S_IMODE(path.stat().st_mode)&0o077,0)

    def test_terminal_display_and_option_indices_match_every_published_question(self):
        bank = questionnaire()
        selected_behavior = {key: i % 4 for i, key in enumerate(bank['capabilities'])}
        selected_samples = {key: i % 3 for i, key in enumerate(bank['samples'])}
        tokens = [''] * 8 + [str(value+1) for value in (*selected_behavior.values(), *selected_samples.values())] + ['']
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'indices.json'; result = run_cli('--save-v3', path, stdin='\n'.join(tokens)+'\n')
            self.assertEqual(result.returncode, 0, result.stderr)
            answers = parse_local_journal(path.read_bytes()).journal.assessment_draft.answers
            self.assertEqual(answers.behavior, selected_behavior);self.assertEqual(answers.samples, selected_samples)
            position = 0
            # The key/number alone is insufficient if a different description was shown.
            for question in bank['capabilities'].values():
                menu = [question['question'], question['behavior'], *[f'  {n}. {v}' for n,v in enumerate(bank['behavior_options'],1)]]
                position = result.stdout.index('\n'.join(menu), position) + len('\n'.join(menu))
            for example in bank['samples'].values():
                sheet = [example['prompt'], *['  '+' | '.join(row) for row in (example['columns'], *example['rows'])], '',
                         example['question'], *[f'  {n}. {v}' for n,v in enumerate(example['choices'],1)]]
                position = result.stdout.index('\n'.join(sheet), position) + len('\n'.join(sheet))

    def test_no_answer_does_not_invent_task_mark_or_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'zero.json';r=run_cli('--save-v3',p,stdin=inputs(False));self.assertEqual(r.returncode,0,r.stderr)
            v=json.loads(p.read_bytes());self.assertEqual(v['entries'],{});self.assertEqual(v['history']['attempts'],[])
            self.assertTrue(all(x is None for group in v['assessment_draft']['answers'].values() for x in group.values()))

    def test_normal_legacy_output_not_retrospectively_relabelled(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'legacy.json';r=run_cli('--save',p,stdin=inputs());self.assertEqual(r.returncode,0,r.stderr)
            data=json.loads(p.read_bytes());self.assertEqual(data['version'],1);self.assertNotIn('assessment_draft',data)
            restored=parse_local_journal(p.read_bytes());self.assertEqual(restored.draft_status,'legacy_unversioned')
            self.assertEqual(set(restored.journal.entries),{'quality'});self.assertIsNone(restored.journal.assessment_draft)

    def test_preexisting_file_and_cancel_and_conflicting_flags_do_not_write(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=(Path(d)/s for s in ('one.json','two.json'));a.write_bytes(b'Original')
            for opts,stdin in [(('--save-v3',a),''),(('--save',a),inputs()),(('--save-v3',b),''),(('--save-v3',b,'--save',a),'')]:
                self.assertNotEqual(run_cli(*opts,stdin=stdin).returncode,0);self.assertEqual(a.read_bytes(),b'Original');self.assertFalse(b.exists())

    def test_unverified_bank_stops_before_reading_any_answer_or_writing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'unverified.json'
            with patch('sys.argv',['assess_cli','--save-v3',str(p)]), patch.object(assess_cli,'sealed_revision',return_value=False), patch.object(assess_cli,'read_profile',side_effect=AssertionError('unexpected prompt')), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
                assess_cli.main()
            self.assertNotEqual(e.exception.code,0);self.assertFalse(p.exists())

    def test_changed_report_revision_never_written_as_current(self):
        genuine=assess_cli.evaluate_assessment
        def other(prof,answers):return genuine(prof,answers)|{'method_version':'another-method'}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'foreign.json'
            with patch('sys.argv',['assess_cli','--save-v3',str(p)]), patch.object(assess_cli,'evaluate_assessment',side_effect=other),patch('builtins.input',side_effect=inputs().splitlines()),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as e:
                assess_cli.main()
            self.assertNotEqual(e.exception.code,0);self.assertFalse(p.exists())
