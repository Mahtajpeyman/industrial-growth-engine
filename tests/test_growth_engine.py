import json, tempfile, threading, unittest
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from src import growth_engine as g

class TestV2(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.db=Path(self.tmp.name)/'test.db'; g.init(self.db); self.rows=g.source_accounts()
    def tearDown(self): self.tmp.cleanup()
    def test_synthetic_source_and_no_pii(self):
        self.assertEqual(len(self.rows),100)
        for r in self.rows: self.assertTrue(g.normalize(r)['domain'].endswith('.invalid'))
    def test_unknown_not_negative(self): self.assertEqual(g.score(dict.fromkeys(g.WEIGHTS,None)),(0,100,0,'B'))
    def test_replay_conflict(self):
        self.assertEqual(g.ingest(self.db,'a',self.rows[0])['result'],'created'); self.assertEqual(g.ingest(self.db,'a',self.rows[0])['result'],'replay')
        with self.assertRaises(ValueError): g.ingest(self.db,'a',self.rows[1])
    def test_upsert_and_dedupe(self):
        g.ingest(self.db,'a',self.rows[0]); changed={**self.rows[0],'domain':self.rows[0]['domain'].upper(),'evidence':'Synthetic revised evidence.'}
        self.assertEqual(g.ingest(self.db,'b',changed)['result'],'updated'); self.assertEqual(g.snapshot(self.db)['metrics']['accounts'],1)
    def test_invalid_account(self):
        for row in [{**self.rows[0],'domain':'example.com'},{**self.rows[0],'signals':{}},{**self.rows[0],'role':'a@b.invalid'}]:
            with self.assertRaises(ValueError): g.ingest(self.db,'a',row)
    def test_review_gate_and_suppression(self):
        r=self.rows[0]; g.ingest(self.db,'a',r); domain=r['domain']; g.draft(self.db,domain)
        with self.assertRaises(ValueError): g.simulate_reply(self.db,domain,'interested')
        self.assertFalse(g.review(self.db,domain,'approved')['sent']); g.simulate_reply(self.db,domain,'unsubscribe'); g.ingest(self.db,'b',r)
        with self.assertRaises(ValueError): g.draft(self.db,domain)
        self.assertEqual(g.snapshot(self.db)['metrics']['live_emails_sent'],0)
    def test_no_draft_for_tier_b(self):
        r=self.rows[1]; g.ingest(self.db,'a',r)
        with self.assertRaises(ValueError): g.draft(self.db,r['domain'])
    def test_reply_rules(self):
        for msg,expected in [('Please book a demo','interested'),('Not interested','not_interested'),('Next quarter','not_now'),('Unsubscribe, even though interested','unsubscribe'),('Thanks','unknown')]: self.assertEqual(g.classify_reply(msg),expected)
    def test_claude_transport_contract(self):
        response={'content':[{'type':'text','text':json.dumps({'hypothesis':'Fictional hypothesis','discovery_question':'Which checks matter?'})}]}
        self.assertEqual(g.research(self.rows[0],'claude',lambda req:response)['provider'],'claude_requires_review')
        with self.assertRaises(ValueError): g.research(self.rows[0],'claude',lambda req:{'content':[{'type':'text','text':'bad'}]})
    def test_http_auth_and_replay(self):
        s=g.serve(self.db,0,'test-secret'); th=threading.Thread(target=s.serve_forever,daemon=True); th.start(); url=f'http://127.0.0.1:{s.server_port}'
        try:
            with self.assertRaises(HTTPError) as err: urlopen(url+'/api/metrics')
            self.assertEqual(err.exception.code,401)
            payload=json.dumps({'event_id':'http-1','account':self.rows[0]}).encode()
            for expected in [201,200]:
                with urlopen(Request(url+'/webhook/accounts',data=payload,headers={'Authorization':'Bearer test-secret','Content-Type':'application/json'})) as resp: self.assertEqual(resp.status,expected)
            with urlopen(Request(url+'/api/metrics',headers={'Authorization':'Bearer test-secret'})) as r: self.assertEqual(json.load(r)['accounts'],1)
        finally:s.shutdown();s.server_close();th.join()
    def test_malformed_structured_output(self):
        for value in [[], ['hypothesis','discovery_question'], {'hypothesis':'   ','discovery_question':'Question?'}, None]:
            response={'content':[{'type':'text','text':json.dumps(value)}]}
            with self.assertRaises(ValueError): g.research(self.rows[0],'claude',lambda req:response)
    def test_score_strict_types(self):
        for value in [1,'true',[],{}]:
            with self.assertRaises(ValueError): g.score({**dict.fromkeys(g.WEIGHTS,True),next(iter(g.WEIGHTS)):value})
    def test_conservative_reply(self):
        for msg,expected in [(None,'unknown'),("Don't schedule a meeting",'unknown'),("Do not contact me",'unsubscribe'),("opt-out",'unsubscribe'),("No longer interested",'not_interested')]:
            self.assertEqual(g.classify_reply(msg),expected)
    def test_claude_review_cases(self):
        for message,expected in [('Not really interested','unknown'),('Please take me off your list','unsubscribe'),('STOP','unsubscribe'),('Can we schedule a meeting later this week?','interested'),('Thanks, no.\n> Would you book a demo?','unknown'),('abmelden','unsubscribe')]:
            self.assertEqual(g.classify_reply(message),expected)
        with self.assertRaises(ValueError): g.score({})
        payload={'content':[{'type':'text','text':'{"hypothesis":"Demo","discovery_question":"Question?"}'}],'stop_reason':'max_tokens'}
        with self.assertRaises(ValueError): g.research(self.rows[0],'claude',lambda req:payload)
    def test_full_demo(self):
        m=g.demo(Path(self.tmp.name)/'demo.db',Path(self.tmp.name)/'out')['metrics']; self.assertEqual(m['accounts'],100); self.assertEqual(m['benchmark']['replayed'],1); self.assertEqual(m['live_crm_writes'],0); self.assertEqual(sum(m['draft_statuses'].values()),40)

if __name__=='__main__': unittest.main(verbosity=2)
