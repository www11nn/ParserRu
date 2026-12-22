import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from contextlib import closing
from database import get_db
from parser import parse_html

def now():
    return datetime.now(timezone.utc).isoformat()

def record_observation(conn, product, run_id, price, error=None):
    previous = conn.execute("SELECT price FROM observations WHERE product_id=? AND status='success' ORDER BY id DESC LIMIT 1", (product['id'],)).fetchone()
    old_price = previous['price'] if previous else None
    observed_at = now()
    cursor = conn.execute('INSERT INTO observations (product_id,run_id,observed_at,price,status,error) VALUES (?,?,?,?,?,?)', (product['id'],run_id,observed_at,None if error else price,'error' if error else 'success',error))
    if error:
        return []
    reasons = []
    if old_price is not None and price < old_price:
        reasons.append('price_drop')
    target = product['target_price']
    if target is not None and price <= target and (old_price is None or old_price > target):
        reasons.append('target_reached')
    if reasons:
        conn.execute('INSERT INTO events (id,product_id,observation_id,old_price,new_price,observed_at,reasons) VALUES (?,?,?,?,?,?,?)', (str(uuid.uuid4()),product['id'],cursor.lastrowid,old_price,price,observed_at,json.dumps(reasons)))
    return reasons

def run_check(product_id, load_html):
    with closing(get_db()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        product = conn.execute('''SELECT products.*, sources.domain, sources.title_selector, sources.price_selector FROM products JOIN sources ON products.source_id=sources.id WHERE products.id=? AND products.active=1 AND sources.active=1''', (product_id,)).fetchone()
        if product is None:
            raise ValueError('Активный товар не найден')
        run_id = conn.execute('INSERT INTO runs (started_at,result) VALUES (?,?)', (now(),'running')).lastrowid
        try:
            title, price = parse_html(load_html(product), product['title_selector'], product['price_selector'])
            error = None
        except (ValueError, OSError) as exc:
            price, error = None, str(exc) or 'Ошибка проверки'
        reasons = record_observation(conn, product, run_id, price, error)
        conn.execute('UPDATE runs SET result=? WHERE id=?', ('error' if error else 'success',run_id))
        return {'price':price,'error':error,'reasons':reasons}

def run_fixture(product_id, filename):
    if filename not in {'normal.html','spaces.html','comma.html','missing.html','invalid.html','changed.html'}:
        raise ValueError('Неизвестный учебный сценарий')
    def load_html(product):
        if product['domain'] != 'demo.example':
            raise ValueError('Только для учебных товаров')
        return (Path(__file__).parent/'fixtures'/filename).read_text(encoding='utf-8')
    return run_check(product_id,load_html)
