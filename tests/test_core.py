import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import database
from parser import normalize_price, parse_html
from monitor import run_fixture
from remote_source import validate_remote_url, public_ip
from product_rules import validate_product

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = database.DB_PATH
        database.DB_PATH = Path(self.tmp.name)/'test.db'
        database.init_db()
        with closing(database.get_db()) as c, c:
            c.execute("INSERT INTO sources(name,domain,title_selector,price_selector) VALUES ('Demo','demo.example','h1','.price')")
            c.execute("INSERT INTO products(source_id,title,url,target_price) VALUES (1,'Товар','https://demo.example/item',95000)")
    def tearDown(self):
        database.DB_PATH = self.old
        self.tmp.cleanup()
    def test_price(self):
        self.assertEqual(normalize_price('1 299,50 ₽'),129950)
        self.assertEqual(normalize_price('12\u00a0500 ₽'),1250000)
        for value in ('0','-100','неизвестно'):
            with self.assertRaises(ValueError): normalize_price(value)
    def test_event_and_errors(self):
        self.assertEqual(run_fixture(1,'normal.html')['price'],100000)
        self.assertEqual(run_fixture(1,'changed.html')['reasons'],['price_drop','target_reached'])
        self.assertEqual(run_fixture(1,'changed.html')['reasons'],[])
        self.assertIsNone(run_fixture(1,'missing.html')['price'])
        self.assertIsNone(run_fixture(1,'invalid.html')['price'])
        database.init_db()
        with closing(database.get_db()) as c:
            events=c.execute('SELECT * FROM events').fetchall()
            self.assertEqual(len(events),1)
            self.assertEqual(json.loads(events[0]['reasons']),['price_drop','target_reached'])
            self.assertEqual(c.execute('SELECT COUNT(*) FROM observations').fetchone()[0],5)
            self.assertIsNone(c.execute('SELECT price FROM observations ORDER BY id DESC').fetchone()[0])
    def test_security(self):
        for url in ('http://parsinger.ru/html/watch/1/1_1.html','https://127.0.0.1/','https://localhost/','https://parsinger.ru@localhost/'):
            with self.assertRaises(ValueError): validate_remote_url(url)
        with patch('socket.getaddrinfo',return_value=[(2,1,6,'',('127.0.0.1',443))]):
            with self.assertRaises(ValueError): public_ip('parsinger.ru')
    def test_product_validation(self):
        _, errors=validate_product({'title':'A','url':'https://localhost/test','target_price':'0'},'demo.example')
        self.assertIn('url',errors); self.assertIn('target_price',errors)
    def test_all_fixtures(self):
        expected = {'normal.html':100000,'changed.html':90000,'spaces.html':1250000,'comma.html':129950,'missing.html':None,'invalid.html':None}
        for name, price in expected.items():
            with self.subTest(name=name):
                result=run_fixture(1,name)
                self.assertEqual(result['price'],price)
                self.assertEqual(bool(result['error']),price is None)
    def test_web_and_export(self):
        import app as web
        from bs4 import BeautifulSoup
        from decimal import Decimal
        run_fixture(1,'normal.html')
        run_fixture(1,'changed.html')
        client=web.app.test_client()
        page=client.get('/')
        self.assertEqual(page.status_code,200)
        soup=BeautifulSoup(page.data,'html.parser')
        self.assertIsNotNone(soup.select_one('#price-chart'))
        self.assertIsNone(soup.select_one('#club-panel'))
        self.assertNotIn('fm.js',page.get_data(as_text=True))
        self.assertEqual(client.post('/check/1',data={'fixture':'changed.html'}).status_code,400)
        token=soup.select_one('input[name=csrf_token]')['value']
        self.assertEqual(client.post('/check/1',data={'fixture':'changed.html','csrf_token':token}).status_code,302)
        first=client.get('/events/export')
        second=client.get('/events/export')
        self.assertEqual(first.data,second.data)
        payload=json.loads(first.data,parse_float=Decimal)
        self.assertEqual(payload['version'],1)
        self.assertEqual(len(payload['events']),1)
        event=payload['events'][0]
        self.assertEqual(event['old_price'],Decimal('1000.00'))
        self.assertEqual(event['new_price'],Decimal('900.00'))
        self.assertEqual(event['title'],'Товар')
        self.assertEqual(event['reasons'],['price_drop','target_reached'])
        self.assertEqual(set(event),{'id','product_id','title','url','old_price','new_price','currency','observed_at','reasons'})

if __name__=='__main__': unittest.main()
