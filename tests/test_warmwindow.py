import tempfile, unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from app.engine import fresh, reserve, cancel, seed
from app.local_dynamo import start
from app.store import Store
from app.web import route

class EngineTests(unittest.TestCase):
    def test_accessible_capacity_is_reserved(self):
        s=fresh()
        for _ in range(3): self.assertEqual(reserve(s,'10:15',False)['status'],'reserved')
        self.assertEqual(reserve(s,'10:15',False)['status'],'waiting')
        self.assertEqual(reserve(s,'10:15',True)['status'],'reserved')
    def test_earliest_available_and_fifo_promotion(self):
        s=fresh(); first=reserve(s,'10:15',True); w1=reserve(s,'10:15',True); w2=reserve(s,'10:15',True)
        cancel(s,first['token']); self.assertEqual(w1['status'],'reserved'); self.assertEqual(w2['status'],'waiting')
        cancel(s,w1['token']); self.assertEqual(w2['status'],'reserved')
    def test_earliest_constraint(self):
        s=fresh(); reserve(s,'10:15',True); w=reserve(s,'10:15',True); b=reserve(s,'09:00',True); cancel(s,b['token']); self.assertEqual(w['status'],'waiting')
    def test_invalid_inputs(self):
        s=fresh()
        for t,a in [('11:00',False),('09:00','yes')]:
            with self.assertRaises(ValueError): reserve(s,t,a)
        with self.assertRaises(ValueError): cancel(s,'bad')
    def test_next_window(self):
        s=seed(); self.assertEqual(reserve(s,'09:00',False)['slot'],'09:30')

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.path=str(Path(self.temp.name)/'test.sqlite'); self.srv=start(self.path); self.endpoint=f'http://127.0.0.1:{self.srv.server_port}'; self.store=Store(endpoint=self.endpoint)
    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); self.temp.cleanup()
    def test_concurrent_last_accessible_seat(self):
        def book(_): return self.store.mutate(lambda s:reserve(s,'10:15',True))[0]
        with ThreadPoolExecutor(max_workers=6) as pool: results=list(pool.map(book,range(6)))
        self.assertEqual(sum(b['status']=='reserved' for b in results),1); self.assertEqual(sum(b['status']=='waiting' for b in results),5)
        self.assertEqual(len({b['token'] for b in results}),6)
        self.assertEqual(self.store.get()[0],6)
    def test_persistence_and_release(self):
        b,_=self.store.mutate(lambda s:reserve(s,'10:15',True)); w,_=self.store.mutate(lambda s:reserve(s,'10:15',True))
        another=Store(endpoint=self.endpoint); another.mutate(lambda s:cancel(s,b['token'])); _,s=another.get()
        self.assertEqual(next(x for x in s['bookings'] if x['token']==w['token'])['status'],'reserved')
    def test_routes(self):
        self.assertEqual(route(self.store,'GET','/')[0],200); self.assertEqual(route(self.store,'GET','/api/state')[0],200)
        self.assertEqual(route(self.store,'POST','/api/reserve','{"earliest":"10:15","accessible":true}')[0],201)
        self.assertEqual(route(self.store,'POST','/api/reserve','{}')[0],400); self.assertEqual(route(self.store,'POST','/api/reset','{}')[0],200)
        self.assertEqual(route(self.store,'GET','/bad')[0],404)
if __name__=='__main__': unittest.main()
