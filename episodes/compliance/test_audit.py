"""Synthetic, offline structural tests; no API, no media downloads, no publication."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import audit as a

REF='https://example.org/study'
PAGE='https://example.org/source'
PREVIEW='e'*64


def fixture(episode_id='2026-12-27-0800'):
    return {'id':episode_id,'producer':'producer','title':'Density changes outcomes #Shorts','description':f'AI-generated narration. Lab A Lab B {REF} {PAGE}',
            'script':'What determines the strength of the beam? A calculation explains why shape changes how much it bends.',
            'editorial':{'topic':'structural mechanics','hook_style':'question','structure':'prediction and measurement','visual_style':'mechanism diagrams','narrator_id':'voice-a','delivery':'curious','thesis':'A calculation connects geometry to bending stiffness.',
                         'claims':[{'claim':'Geometry changes bending stiffness.','source_refs':[REF]}]},
            'sources':[{'url':'https://example.org/a.mp4','page':PAGE,'sha256':'a'*64,'credit':'Lab A','rights_evidence':'Recorded license and commercial rights evidence.'},
                       {'url':'https://example.org/b.mp4','page':PAGE,'sha256':'b'*64,'credit':'Lab B','rights_evidence':'Recorded license and commercial rights evidence.'}],
            'shots':[{'source':i%2,'start':i*10.,'duration':5.,'mode':'wide'} for i in range(6)],
            'graphics':[{'start':1.,'end':4.,'kind':'context','heading':'Test geometry','lines':['Square section'],'source_ref':REF},
                        {'start':8.,'end':12.,'kind':'mechanism','heading':'Bending mechanism','lines':['Force','Deflection'],'source_ref':REF}]}


def write(path, obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf-8')
    return path


def quality(m):
    m['review']={'reviewer':'technical-qc','verdict':'APPROVED','manifest_sha256':a.manifest_digest(m),'preview_sha256':PREVIEW,'preview_run_id':123}
    return m


def approval(m):
    return {'reviewer':'editorial-compliance','verdict':'APPROVED','issues':[], 'manifest_sha256':a.manifest_digest(m),'preview_sha256':PREVIEW,'preview_run_id':123,
            'checks':dict.fromkeys(a.CHECKS,True),'evidence':{key:'Specific evidence recorded for '+key for key in a.CHECKS},'exceptions':[]}


class TestAudit(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.m=fixture();self.path=self.root/'draft.json'
    def tearDown(self): self.tmp.cleanup()
    def run_audit(self, require=False, strict=None):
        write(self.path,self.m);return a.audit(self.path,self.root,require,strict)
    def sidecar(self, ap=None):
        quality(self.m);write(self.root/f'episodes/compliance/approvals/{self.m["id"]}.json',ap if ap is not None else approval(self.m))
    def test_preflight_valid(self):
        r=self.run_audit(strict=True);self.assertEqual(r['status'],'PREFLIGHT_OK');self.assertEqual(r['metrics']['distinct_graphics'],2)
    def test_approval_valid(self):
        self.sidecar();self.assertEqual(self.run_audit(True)['status'],'APPROVED_GATE')
    def test_missing_approval_and_wrong_identity(self):
        self.assertEqual(self.run_audit(True)['status'],'HOLD')
        ap=approval(self.m);ap['reviewer']='producer';self.sidecar(ap)
        self.assertIn('approval_identity',[x['code'] for x in self.run_audit(True)['findings']])
    def test_stale_review_and_preview(self):
        self.sidecar();self.m['title']='Changed title';r=self.run_audit(True)
        self.assertIn('approval_manifest',[x['code'] for x in r['findings']])
        quality(self.m);self.m['review']['audio_evidence']={'preview_sha256':'f'*64};self.sidecar(approval(self.m));self.m['review']['audio_evidence']={'preview_sha256':'f'*64}
        self.assertIn('approval_preview',[x['code'] for x in self.run_audit(True)['findings']])
    def test_missing_run_id(self):
        self.sidecar();self.m['review'].pop('preview_run_id');self.assertIn('approval_run',[x['code'] for x in self.run_audit(True)['findings']])
    def test_duplicate_and_overlap(self):
        old=copy.deepcopy(self.m);old['id']='2026-12-26-0800';quality(old)
        write(self.root/f'episodes/daily/queue/{old["id"]}.json',old)
        r=self.run_audit();codes=[x['code'] for x in r['findings']]
        self.assertIn('duplicate_script',codes);self.assertIn('duplicate_title',codes);self.assertIn('source_overlap',codes);self.assertEqual(r['status'],'HOLD')
    def test_faux_cut(self):
        self.m['shots'][1].update(source=0,start=5.); r=self.run_audit()
        self.assertIn('faux_cut',[x['code'] for x in r['findings']])
    def test_graphic_and_claim_missing(self):
        self.m['graphics'][0]['source_ref']='https://example.org/uncited';self.m['editorial']['claims']=[]
        r=self.run_audit(strict=True);codes=[x['code'] for x in r['findings']];self.assertIn('graphics_minimum',codes);self.assertIn('claim_trace',codes)
    def test_comparison_invalid(self):
        self.m['graphics'][0].update(kind='comparison',lines=['One','Two'],values=[1,-1],unit='meters')
        self.assertIn('graphics_comparison',[x['code'] for x in self.run_audit(strict=True)['findings']])
    def test_short_style_is_advice(self):
        self.m['shots'][0]['duration']=6.;r=self.run_audit()
        self.assertEqual(r['status'],'PREFLIGHT_OK');self.assertIn('shot_duration',[x['code'] for x in r['findings']])
        self.m['graphics']=[];self.assertEqual(self.run_audit()['status'],'PREFLIGHT_OK')  # Shorts carry no panels
    def test_exceptions_scope(self):
        self.m['shots'][0]['duration']=6.;r=self.run_audit(strict=True);f=next(x for x in r['findings'] if x['code']=='shot_duration');self.assertTrue(f['exceptionable']);self.assertEqual(r['status'],'HOLD')
        ap=approval(self.m);ap['exceptions']=[{'finding_id':f['finding_id'],'reason':'A measured explanatory graphic changes at the experiment result, making the useful shot observable.'}]
        self.sidecar(ap);r=self.run_audit(True,strict=True);self.assertEqual(r['status'],'APPROVED_GATE');self.assertEqual(r['resolved_by_exception'],[f['finding_id']])
        self.m['graphics']=[];ap=approval(self.m);ap['exceptions']=[{'finding_id':'graphics_minimum:episode','reason':'This reason cannot waive the required distinct explanatory graphics.'}];self.sidecar(ap)
        self.assertEqual(self.run_audit(True,strict=True)['status'],'HOLD')
    def test_documentary_chapters_and_hash(self):
        self.m=fixture('2026-12-28');self.m['description']+= ' Lab C'
        self.m['chapters']=[]
        for i in range(1,4):
            c=fixture(); c['script']+=f' Chapter {i}.'
            for g in c['graphics']:
                g['heading']+=f' {i}';g['lines'][0]+=f' stage {i}'
            for sh in c['shots']:sh['start']+=i*100
            rel=f'episodes/documentaries/chapters/{self.m["id"]}/{i:02}.json';p=write(self.root/rel,c)
            self.m['chapters'].append({'path':rel,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
        self.assertEqual(self.run_audit()['status'],'PREFLIGHT_OK');self.assertEqual(self.run_audit()['metrics']['distinct_graphics'],6)
        p=self.root/self.m['chapters'][0]['path'];p.write_text('{}')
        with self.assertRaises(ValueError):self.run_audit()
    def test_legacy_and_cli_exit(self):
        self.m=fixture('2026-12-26-0800');self.m.pop('editorial');self.assertEqual(self.run_audit(True)['status'],'legacy_advisory')
        self.m=fixture();self.m.pop('editorial');write(self.path,self.m)
        cmd=[sys.executable,str(Path(a.__file__)),'--manifest',str(self.path),'--root',str(self.root),'--out',str(self.root/'report.json')]
        self.assertEqual(subprocess.run(cmd).returncode,0);self.assertEqual(json.loads((self.root/'report.json').read_text())['status'],'HOLD')
        self.assertEqual(subprocess.run(cmd+['--require-approval']).returncode,1)


if __name__=='__main__':unittest.main()
