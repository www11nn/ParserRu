import re
from urllib.parse import urlsplit
from parser import normalize_price


def validate_product(form, domain):
    errors = {}
    title = form.get('title', '').strip()
    url = form.get('url', '').strip()
    target = form.get('target_price', '').strip()
    if not title or len(title) > 160:
        errors['title'] = 'Введите название (от 1 до 160 символов).'
    try:
        parts = urlsplit(url)
        if (len(url) > 2000 or not url or re.search(r'[\s\\\x00-\x1f\x7f]', url)
            or parts.scheme != 'https' or parts.netloc.lower() != domain
            or parts.hostname != domain or parts.username is not None
            or parts.password is not None or parts.port is not None
            or parts.fragment or not parts.path.strip('/')):
            raise ValueError()
    except ValueError:
        errors['url'] = f'Укажите HTTPS-ссылку на товар домена {domain} без порта и фрагмента.'
    price = None
    if target:
        try:
            if len(target) > 24:
                raise ValueError()
            price = normalize_price(target)
            if not 0 < price <= 9_000_000_000_000:
                raise ValueError()
        except (ValueError, ArithmeticError):
            errors['target_price'] = 'Введите положительную цену в рублях, например 950,50.'
    return (title, url, price, int(form.get('active') == '1')), errors
