import re
from decimal import Decimal
from bs4 import BeautifulSoup

def normalize_price(text):
    text = re.sub(r'(₽|руб\.?|RUB)$', '', text.strip(), flags=re.I).strip()
    pattern = r'(?:[0-9]+|[0-9]{1,3}(?:[ \u00a0\u202f][0-9]{3})+)(?:[,.][0-9]{1,2})?'
    if not re.fullmatch(pattern, text) or len(text) > 24:
        raise ValueError('Некорректная цена')
    price = Decimal(re.sub(r'\s+', '', text).replace(',', '.'))
    if not 0 < price <= 90_000_000_000:
        raise ValueError('Цена вне допустимого диапазона')
    return int(price * 100)

def parse_html(html, title_selector, price_selector):
    soup = BeautifulSoup(html, 'html.parser')
    title = soup.select_one(title_selector)
    price = soup.select_one(price_selector)
    if title is None or not title.get_text(strip=True):
        raise ValueError('Название товара не найдено')
    if price is None:
        raise ValueError('Цена товара не найдена')
    return title.get_text(strip=True), normalize_price(price.get_text(' ', strip=True))
