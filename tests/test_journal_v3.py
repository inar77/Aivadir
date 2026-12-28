"""Authoritative v3 compatibility, migration, privacy and revision tests."""
from copy import deepcopy
from dataclasses import replace
import json
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

import assessment as assess
import assessment_catalog as bank
from api_privacy import MAX_BODY_BYTES
from catalog import SKILLS
from journal_seal import bank_digest, method_digest, verify_revision, sealed_revision, BANK_SEALS, METHOD_SEALS, canonical_rules
from journal_v3 import (MAX_DETACHED, LocalJournalV3, RestoreV3Request, parse_local_journal,
                        project_restore, upgrade_local_journal)
from main import app
from planner import Journal

URL = '/api/plan/restore-v3'
ID = '00000000-0000-4000-8000-000000000001'


def core(version=3):
    return dict(version=version, profile=dict(skills=dict.fromkeys(SKILLS),topics=[],goal='explore',
        sector='all',style=[None]*3,minutes=30,onsite=False),
        entries={'line':{'done':False,'due':'2026-12-29','duty':True}}, samples={'stock':False})


def answers():
    return {'behavior':{'diagnosis':0},'samples':{'cycle':1,'batch':None}}


def draft(bank_version=assess.BANK_VERSION, method_version=assess.METHOD_VERSION, **overrides):
    return dict(encoding='choice-index.v1',bank_version=bank_version,method_version=method_version,
                answers=answers(),**overrides)


def history(bank_version='retired-bank', method_version='retired-method', pointer=ID):
    return dict(version=1,active_attempt_id=pointer,attempts=[dict(attempt_id=ID,
       saved_at='2024-02-29T10:15:30.125Z',bank_version=bank_version,method_version=method_version,
       skills=[dict(id='retired_skill',label='Archiwalny obszar',attempted=1,correct=0,total=4)])])


def file_v3(active=None, book=None, detached=None):
    return dict(core(),assessment_draft=active,
                history=book if book is not None else history(pointer=None),
                detached_drafts=detached if detached is not None else [])


class JournalV3Tests(TestCase):
    def setUp(self):
        self.api = TestClient(app)
        self.addCleanup(self.api.close)

    def send(self, body, status=200):
        r=self.api.post(URL,json=body)
        self.assertEqual(r.status_code,status,r.text)
        self.assertEqual(r.headers['cache-control'],'no-store')
        self.assertNotIn('set-cookie',r.headers)
        return r.json()

    def test_api_round_trip_never_evaluates_or_persists(self):
        payload=dict(core(),assessment_draft=draft())
        with patch.object(assess,'evaluate_assessment',side_effect=AssertionError('do not grade')):
            first=self.send(payload)
            self.assertEqual(first,dict(payload,draft_status='ready'))
            self.assertEqual(self.send(payload),first)
            blank=dict(core(),assessment_draft=None)
            self.assertEqual(self.send(blank),dict(blank,draft_status='empty'))
            self.assertEqual(self.send(payload),first)

    def test_api_noncurrent_versions_preserve_core_without_echo(self):
        for d in [draft(bank_version='retired-marker'),draft(method_version='different-method'),
                  draft('retired-marker','different-method')]:
            d['answers']['samples']['old-question']=2
            out=self.send(dict(core(),assessment_draft=d))
            self.assertEqual(out,dict(core(),assessment_draft=None,draft_status='version_mismatch'))
            self.assertNotIn('old-question',json.dumps(out))
            self.assertNotIn('retired-marker',json.dumps(out))

    def test_current_revision_unknown_id_detaches_entire_candidate_never_subset(self):
        for group in ('behavior','samples'):
            d=draft();d['answers'][group]['removed']=1
            self.assertEqual(self.send(dict(core(),assessment_draft=d)),
                             dict(core(),assessment_draft=None,draft_status='question_mismatch'))

    def test_v1_v2_legacy_unknown_ids_and_current_looking_snapshot_never_activate(self):
        for version in (1,2):
            file=dict(core(version),assessment={'samples':{'removed':1,'cycle':2}})
            if version==2:
                file['history']=history(assess.BANK_VERSION,assess.METHOD_VERSION)
            before=deepcopy(file)
            self.assertEqual(self.api.post('/api/plan/restore',json=file).status_code,422)
            result=upgrade_local_journal(file)
            j=result.journal
            self.assertEqual(result.draft_status,'legacy_unversioned'); self.assertEqual(file,before)
            self.assertIsNone(j.assessment_draft); self.assertIsNone(j.history.active_attempt_id)
            self.assertEqual(len(j.history.attempts),int(version==2))
            self.assertEqual(len(j.detached_drafts),1)
            detached=j.detached_drafts[0]
            self.assertIsNone(detached.bank_version);self.assertIsNone(detached.method_version)
            self.assertEqual(detached.answers.model_dump(), {'behavior':{},'samples':file['assessment']['samples']})
            self.assertEqual(detached.saved_snapshot_id,ID if version==2 else None)
            projected=project_restore(j).model_dump(mode='json');self.assertEqual(projected,dict(core(),assessment_draft=None))
            self.assertEqual(self.send(projected),dict(projected,draft_status='empty'))
            self.assertEqual(upgrade_local_journal(j.model_dump(mode='json')).journal,j)

    def test_old_api_still_allows_valid_v1_v2_and_never_accepts_v3(self):
        for version in (1,2):
            file=dict(core(version),assessment=answers())
            if version==2:file['history']=history()
            self.assertEqual(self.api.post('/api/plan/restore',json=file).json(),file)
            self.assertEqual(Journal.model_validate(file).version,version)
        self.assertEqual(self.api.post('/api/plan/restore',json=file_v3()).status_code,422)
        self.assertEqual(self.send(dict(core(),assessment_draft=None))['draft_status'],'empty')

    def test_v3_current_active_and_detached_coexist_with_exact_lineage(self):
        book=history(assess.BANK_VERSION,assess.METHOD_VERSION)
        active=draft(saved_snapshot_id=ID)
        old=draft('retired','old',saved_snapshot_id=ID)
        # Even a detached *current* revision isn't automatically restored.
        retained=draft(saved_snapshot_id=None)
        file=file_v3(active,book,[old,retained]); original=deepcopy(file)
        report=upgrade_local_journal(file)
        self.assertEqual(report.draft_status,'ready');self.assertFalse(report.snapshot_link_reset)
        self.assertEqual(report.journal.model_dump(mode='json'),file);self.assertEqual(file,original)
        projected=project_restore(report.journal).model_dump(mode='json')
        self.assertEqual(projected,dict(core(),assessment_draft=draft()))
        self.assertNotIn(ID,json.dumps(projected));self.assertNotIn('retired',json.dumps(projected))
        self.assertEqual(self.send(projected)['draft_status'],'ready')

    def test_v3_incompatible_version_or_ids_retains_raw_local_history_and_link(self):
        for foreign in [draft('older-bank','older-method',saved_snapshot_id=ID),
                        draft(saved_snapshot_id=ID)]:
            foreign['answers']['samples']['retired']=2
            old=draft('previous','old',saved_snapshot_id=None)
            file=file_v3(foreign,history(),[old]);original=deepcopy(file)
            r=upgrade_local_journal(file);book=r.journal.history
            self.assertIn(r.draft_status,('version_mismatch','question_mismatch'))
            self.assertIsNone(r.journal.assessment_draft);self.assertIsNone(book.active_attempt_id)
            self.assertTrue(r.snapshot_link_reset)
            self.assertEqual(book.model_dump()['attempts'],file['history']['attempts'])
            self.assertEqual([x.model_dump() for x in r.journal.detached_drafts],[old,foreign])
            self.assertEqual(file,original)
            rerun=upgrade_local_journal(r.journal.model_dump(mode='json'))
            self.assertEqual(rerun.journal,r.journal);self.assertEqual(rerun.draft_status,'empty')
            self.assertIsNone(project_restore(rerun.journal).assessment_draft)

    def test_current_draft_cannot_claim_old_snapshot_revision(self):
        r=upgrade_local_journal(file_v3(draft(saved_snapshot_id=ID),history()))
        self.assertEqual(r.draft_status,'ready'); self.assertTrue(r.snapshot_link_reset)
        self.assertIsNone(r.journal.assessment_draft.saved_snapshot_id)
        self.assertIsNone(r.journal.history.active_attempt_id)
        self.assertEqual(r.journal.history.attempts[0].model_dump(),history()['attempts'][0])

    def test_detached_limits_atomic_no_autodrop(self):
        detached=[draft('retired','old',saved_snapshot_id=None) for _ in range(MAX_DETACHED)]
        data=file_v3(draft('stale','old',saved_snapshot_id=None),detached=detached)
        before=deepcopy(data)
        with self.assertRaises(ValueError): upgrade_local_journal(data)
        self.assertEqual(data,before)
        data['assessment_draft']=None
        self.assertEqual(len(upgrade_local_journal(data).journal.detached_drafts),MAX_DETACHED)
        data['detached_drafts'].append(detached[0])
        with self.assertRaises(ValidationError): upgrade_local_journal(data)

    def test_bad_structure_does_not_replace_core(self):
        valid=file_v3(draft(saved_snapshot_id=None));payloads=[]
        for path in ('bank_version','method_version','encoding','answers','saved_snapshot_id'):
            x=deepcopy(valid);del x['assessment_draft'][path];payloads.append(x)
        x=deepcopy(valid);del x['assessment_draft']['answers']['behavior'];payloads.append(x)
        payloads.extend([dict(valid,version=3.0),dict(valid,version=True),dict(valid,version=4),
                         dict(valid,history=None),dict(valid,assessment_draft=draft(bank_version=None,saved_snapshot_id=None)),
                         dict(valid,history=history()),dict(valid,samples={'retired':True})])
        for data in payloads:
            before=deepcopy(data)
            with self.subTest(data=str(data)[:160]), self.assertRaises(ValueError): upgrade_local_journal(data)
            self.assertEqual(data,before)

    def test_http_does_not_accept_local_history_detached_or_uuid(self):
        req=dict(core(),assessment_draft=draft())
        for body in [dict(req,history=history()),dict(req,detached_drafts=[]),
                     dict(req,assessment_draft=draft(saved_snapshot_id=ID)),dict(req,assessment=None)]:
            out=self.send(body,422); self.assertNotIn(ID,json.dumps(out)); self.assertNotIn('input',json.dumps(out))

    def test_malicious_drafts_bounded_no_secret_echo(self):
        valid=dict(core(),assessment_draft=draft());bad=[]
        for key in ('constructor','__proto__','prototype','bad key','x'*41):
            bad.append(dict(valid,assessment_draft=dict(draft(),answers={'behavior':{},'samples':{key:0}})))
        for v in (True,False,-1,3,1.0,'1',{},['secret-marker']):
            bad.append(dict(valid,assessment_draft=dict(draft(),answers={'behavior':{},'samples':{'cycle':v}})))
        d=draft();d['answers']['behavior']={f'old-{i}':1 for i in range(129)};bad.append(dict(valid,assessment_draft=d))
        for value in (None,'x\n','x'*41,'secret marker'):
            bad.append(dict(valid,assessment_draft=draft(bank_version=value)))
        for body in bad:
            with self.subTest(body=str(body)[:150]):
                out=self.send(body,422);self.assertNotIn('secret-marker',json.dumps(out));self.assertNotIn('constructor',json.dumps(out))
        large=json.dumps(valid).encode().ljust(MAX_BODY_BYTES,b' ')
        self.assertEqual(self.api.post(URL,content=large,headers={'content-type':'application/json'}).status_code,200)
        error=self.api.post(URL,content=large+b' ',headers={'content-type':'application/json'})
        self.assertEqual(error.status_code,413);self.assertEqual(error.headers['cache-control'],'no-store')

    def test_pure_local_entry_point_rejects_malformed_and_oversize_bytes(self):
        clean=json.dumps(file_v3()).encode()
        self.assertEqual(parse_local_journal(clean).journal.model_dump(mode='json'),file_v3())
        for payload in [clean[:-1],b'{"version":3,"version":1}',b'{"version":NaN}',
                        b'\xff',b'['*2000+b']'*2000,clean.ljust(MAX_BODY_BYTES+1,b' ')]:
            with self.subTest(payload=payload[:64]),self.assertRaises(ValueError): parse_local_journal(payload)

    def test_empty_legacy_file_does_not_consume_detached_slot_but_explicit_null_does(self):
        for version in (1,2):
            record=dict(core(version),assessment={'behavior':{},'samples':{}})
            if version==2:record['history']=history(pointer=None)
            report=upgrade_local_journal(record)
            self.assertEqual(report.draft_status,'empty'); self.assertEqual(report.journal.detached_drafts,[])
            record['assessment']['samples']['cycle']=None
            report=upgrade_local_journal(record)
            self.assertEqual(report.draft_status,'legacy_unversioned')
            self.assertEqual(report.journal.detached_drafts[0].answers.samples,{'cycle':None})

    def test_normalization_ignores_comments_and_spacing_not_changes_in_rule(self):
        a='def score(x):\n    return x + 1\n'
        b='def score(x):  # preview\n    # another note\n    return   x+1\n'
        c='def score(x):\n    return x + 2\n'
        self.assertEqual(canonical_rules(a),canonical_rules(b))
        self.assertNotEqual(canonical_rules(a),canonical_rules(c))

    def test_seal_bank_and_method_version_in_ci(self):
        self.assertIn(assess.BANK_VERSION,BANK_SEALS);self.assertIn(assess.METHOD_VERSION,METHOD_SEALS)
        self.assertEqual(bank_digest(),BANK_SEALS[assess.BANK_VERSION],
                         'Zmieniono sens banku. Nadaj mu nową wersję i nową pieczęć.')
        self.assertEqual(method_digest(),METHOD_SEALS[assess.METHOD_VERSION],
                         'Zmieniono sposób interpretacji. Nadaj metodzie nową wersję i nową pieczęć.')
        self.assertTrue(verify_revision())
        with patch.dict(bank.SAMPLES,{'cycle':replace(bank.SAMPLES['cycle'],choices=bank.SAMPLES['cycle'].choices[::-1])}):
            self.assertFalse(verify_revision())
        with patch.object(bank, 'SAMPLES', dict(reversed(list(bank.SAMPLES.items())))):
            self.assertFalse(verify_revision())
        with patch.dict(bank.SAMPLES,{'cycle':replace(bank.SAMPLES['cycle'],answer=2)}):
            self.assertFalse(verify_revision())
        with patch.dict(assess.SUPPORT_LABELS,{'supported':'changed-semantics'}):
            self.assertFalse(verify_revision())
        with patch('journal_v3.sealed_revision',return_value=False):
            self.assertEqual(self.send(dict(core(),assessment_draft=draft()))['draft_status'],'version_mismatch')
        self.assertTrue(sealed_revision())
