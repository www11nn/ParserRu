"""One permitted external teaching catalogue. No redirects or proxies."""
import http.client
import ipaddress
import re
import socket
import ssl
import time
import threading
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

DOMAIN = 'parsinger.ru'
EXAMPLE_URL = 'https://parsinger.ru/html/watch/1/1_1.html'
TITLE_SELECTOR = '#p_header'
PRICE_SELECTOR = '#price'
AGENT = 'PriceMonitor'
_lock = threading.Lock()
_last = 0.0
_delay = 1.0


def validate_remote_url(url):
    p = urlsplit(url)
    if (p.scheme != 'https' or p.netloc != DOMAIN or p.fragment or p.query
        or not re.fullmatch(r'/html/(watch|mobile|mouse|hdd|headphones)/[1-5]/[1-5]_\d+\.html', p.path)):
        raise ValueError('Разрешены только HTTPS-карточки учебного каталога parsinger.ru.')
    return p


def public_ip(host):
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    ips = [ipaddress.ip_address(a[4][0]) for a in addresses]
    if not ips or any(not ip.is_global or ip.is_multicast or ip.is_reserved for ip in ips):
        raise ValueError('Источник разрешается в запрещённый IP-адрес.')
    return str(ips[0])


def _get(path, attempts=2):
    global _last
    for i in range(attempts):
        conn = None
        try:
            with _lock:
                ip = public_ip(DOMAIN)
                time.sleep(max(0, _delay - (time.monotonic() - _last)))
                _last = time.monotonic()
                conn = http.client.HTTPSConnection(DOMAIN, timeout=10, context=ssl.create_default_context())
                # Connect to the validated IP, preserving TLS hostname verification.
                conn._create_connection = lambda address, timeout, source_address=None: socket.create_connection((ip, 443), timeout, source_address)
                conn.request('GET', path, headers={'User-Agent': AGENT, 'Accept-Encoding': 'identity'})
                response = conn.getresponse()
                if 300 <= response.status < 400:
                    raise ValueError('Перенаправления запрещены.')
                if response.status >= 500:
                    raise OSError('Ошибка сервера HTTP ' + str(response.status))
                body = response.read(2_000_001)
                if len(body) > 2_000_000:
                    raise ValueError('Ответ слишком большой.')
                return response.status, body
        except (OSError, http.client.HTTPException) as exc:
            if i + 1 == attempts:
                raise ValueError('Не удалось получить страницу: ' + str(exc)) from exc
        finally:
            if conn is not None:
                conn.close()


def fetch_html(product):
    global _delay
    if product['domain'] != DOMAIN:
        raise ValueError('Источник не разрешён.')
    p = validate_remote_url(product['url'])
    status, body = _get('/robots.txt')
    if status == 200:
        rules = RobotFileParser()
        lines = body.decode('utf-8-sig', errors='replace').splitlines()
        # Fail closed for wildcard rules not reliably handled by older Python.
        if any(('*' in line.split(':', 1)[-1] or '$' in line.split(':', 1)[-1])
               for line in lines if line.lower().startswith(('allow:', 'disallow:'))):
            raise ValueError('Сложные правила robots.txt требуют ручной проверки.')
        rules.parse(lines)
        if not rules.can_fetch(AGENT, product['url']):
            raise ValueError('Запрос запрещён robots.txt.')
        rate = rules.request_rate(AGENT)
        _delay = max(1.0, rules.crawl_delay(AGENT) or 1.0, rate.seconds / rate.requests if rate and rate.requests else 1.0)
    elif status not in (404, 410):
        raise ValueError('Не удалось проверить ограничения robots.txt: HTTP ' + str(status))
    status, body = _get(p.path)
    if status != 200:
        raise ValueError('Источник вернул HTTP ' + str(status))
    return body
