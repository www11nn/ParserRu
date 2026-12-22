import os
import json
import secrets
import sqlite3
import tempfile
from pathlib import Path
from decimal import Decimal
from datetime import datetime
from zoneinfo import ZoneInfo
from contextlib import closing

from flask import Flask, render_template, request, redirect, url_for, flash, session, Response
from flask_wtf.csrf import CSRFProtect
from database import get_db, init_db
from monitor import run_fixture, run_check
from remote_source import DOMAIN, EXAMPLE_URL, TITLE_SELECTOR, PRICE_SELECTOR, fetch_html, validate_remote_url
from urllib.parse import urlsplit
from product_rules import validate_product

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
CSRFProtect(app)
init_db()
with closing(get_db()) as conn, conn:
    conn.execute("INSERT OR IGNORE INTO sources (name, domain, title_selector, price_selector) VALUES (?, ?, ?, ?)",
                 ('Parsinger — учебный каталог в интернете', DOMAIN, TITLE_SELECTOR, PRICE_SELECTOR))

@app.template_filter('money')
def money(value):
    if value is None:
        return '—'
    return f'{Decimal(value) / 100:,.2f}'.replace(',', ' ').replace('.', ',') + ' ₽'

@app.template_filter('date')
def format_date(value):
    return datetime.fromisoformat(value).astimezone(ZoneInfo('Europe/Moscow')).strftime('%d.%m.%Y %H:%M:%S')

app.add_template_filter(json.loads, 'from_json')

@app.cli.command('seed-demo')
def seed_demo():
    with closing(get_db()) as conn, conn:
        conn.execute("""INSERT OR IGNORE INTO sources
            (name, domain, title_selector, price_selector)
            VALUES ('Учебный магазин', 'demo.example', 'h1', '.price')""")
        source = conn.execute('SELECT id FROM sources WHERE domain = ?', ('demo.example',)).fetchone()
        conn.execute("""INSERT OR IGNORE INTO products (source_id, title, url, target_price)
            VALUES (?, ?, ?, ?)""", (source['id'], 'Учебные наушники', 'https://demo.example/headphones', 95000))
    print('Учебные данные загружены!')

@app.route('/')
def index():
    with closing(get_db()) as conn:
        products = conn.execute("""SELECT products.*, sources.domain, sources.active AS source_active,
            (SELECT price FROM observations WHERE product_id = products.id AND status = 'success'
            ORDER BY id DESC LIMIT 1) AS current_price
            FROM products JOIN sources ON sources.id = products.source_id ORDER BY products.id""").fetchall()
        history = conn.execute("""SELECT observations.*, products.title FROM observations
            JOIN products ON products.id = observations.product_id ORDER BY observations.id DESC""").fetchall()
        events = conn.execute("""SELECT events.*, products.title FROM events
            JOIN products ON products.id = events.product_id ORDER BY events.observation_id DESC""").fetchall()
        sources = conn.execute('SELECT * FROM sources ORDER BY id').fetchall()
    return render_template('index.html', products=products, history=history, events=events,
                           sources=sources, form_state=session.pop('product_form', {}))

@app.post('/check/<int:product_id>')
def check(product_id):
    try:
        with closing(get_db()) as conn:
            product = conn.execute('SELECT sources.domain FROM products JOIN sources ON sources.id = products.source_id WHERE products.id = ?', (product_id,)).fetchone()
        if not product:
            raise ValueError('Товар не найден.')
        result = run_fixture(product_id, request.form.get('fixture', '')) if product['domain'] == 'demo.example' else run_check(product_id, fetch_html)
        if result['error']:
            flash(result['error'], 'error')
        else:
            flash('Проверка успешно выполнена', 'success')
    except ValueError as error:
        flash(str(error), 'error')
    return redirect(url_for('index', _anchor='products'))


def save_product(product_id=None):
    state = {k: request.form.get(k, '')[:2000] for k in ('title', 'url', 'target_price', 'active')}
    state['id'] = product_id
    errors = {}
    with closing(get_db()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        try:
            domain = urlsplit(state['url'].strip()).hostname
        except ValueError:
            domain = None
        if domain not in ('demo.example', DOMAIN):
            state['errors'] = {'url': 'Разрешены только demo.example и parsinger.ru.'}
            session['product_form'] = state
            return redirect(url_for('index', _anchor='products'))
        source = conn.execute('SELECT * FROM sources WHERE domain = ?', (domain,)).fetchone()
        if not source or not source['active']:
            flash('Источник отсутствует или отключён.', 'error')
            return redirect(url_for('index', _anchor='products'))
        if product_id is not None:
            existing = conn.execute('SELECT * FROM products WHERE id = ? AND source_id = ?', (product_id, source['id'])).fetchone()
            if existing is None:
                flash('Товар не найден или источник изменён.', 'error')
                return redirect(url_for('index', _anchor='products'))
        values, errors = validate_product(request.form, source['domain'])
        if not errors and domain == DOMAIN:
            try:
                validate_remote_url(values[1])
            except ValueError as exc:
                errors['url'] = str(exc)
        if not errors:
            title, url, target, active = values
            # A different URL represents a different monitored page; do not attach old history to it.
            if product_id is not None and url != existing['url'] and conn.execute(
                'SELECT 1 FROM observations WHERE product_id = ? LIMIT 1', (product_id,)).fetchone():
                errors['url'] = 'У товара уже есть история. Для новой ссылки добавьте отдельный товар.'
            if not errors:
                try:
                    if product_id is None:
                        conn.execute('INSERT INTO products (source_id, title, url, target_price, active) VALUES (?, ?, ?, ?, ?)',
                                     (source['id'], title, url, target, active))
                    else:
                        conn.execute('UPDATE products SET title = ?, url = ?, target_price = ?, active = ? WHERE id = ?',
                                     (title, url, target, active, product_id))
                except sqlite3.IntegrityError:
                    errors['url'] = 'Товар с такой ссылкой уже существует.'
    if errors:
        state['errors'] = errors
        session['product_form'] = state
    else:
        flash('Товар добавлен.' if product_id is None else 'Изменения сохранены.', 'success')
    return redirect(url_for('index', _anchor='products'))

@app.post('/products/add')
def add_product():
    return save_product()

@app.post('/products/<int:product_id>/edit')
def edit_product(product_id):
    return save_product(product_id)

def build_events_json():
    with closing(get_db()) as conn:
        rows = conn.execute("""SELECT events.*, products.title, products.url FROM events JOIN products ON products.id = events.product_id ORDER BY events.observation_id""").fetchall()
    # Render decimal numbers directly into JSON, preserving integer kopecks exactly.
    items = []
    for row in rows:
        item = {key: row[key] for key in ('id', 'product_id', 'title', 'url', 'observed_at')}
        item.update(currency='RUB', reasons=json.loads(row['reasons']))
        base = json.dumps(item, ensure_ascii=False)[:-1]
        old = 'null' if row['old_price'] is None else format(Decimal(row['old_price']) / 100, '.2f')
        new = format(Decimal(row['new_price']) / 100, '.2f')
        items.append(base + ', "old_price": ' + old + ', "new_price": ' + new + '}')
    return '{"version":1,"events":[' + ','.join(items) + ']}\n'


@app.get('/events/export')
def export_events():
    return Response(build_events_json().encode('utf-8'),
                    content_type='application/json; charset=utf-8',
                    headers={'Content-Disposition': 'attachment; filename="events.json"'})


@app.post('/events/save')
def save_events():
    folder = Path(__file__).resolve().parent / 'exports'
    temp_path = None
    try:
        folder.mkdir(exist_ok=True)
        content = build_events_json()
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                                         dir=folder, delete=False) as file:
            temp_path = Path(file.name)
            file.write(content)
        os.replace(temp_path, folder / 'events.json')
        flash('JSON сохранён: exports/events.json', 'success')
    except (OSError, sqlite3.Error) as exc:
        flash('Не удалось сохранить JSON: ' + str(exc), 'error')
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    return redirect(url_for('index', _anchor='events'))

@app.post('/sources/<int:source_id>/toggle')
def toggle_source(source_id):
    with closing(get_db()) as conn, conn:
        conn.execute('UPDATE sources SET active = 1 - active WHERE id = ?', (source_id,))
    return redirect(url_for('index', _anchor='sources'))

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5051)
