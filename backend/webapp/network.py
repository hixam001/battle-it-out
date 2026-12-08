# SPDX-License-Identifier: AGPL-3.0-only
"""Where a request came from and how large it may be (SEC-006, SEC-008)."""
import ipaddress

from django.conf import settings
from django.http import JsonResponse


class BodyLimitMiddleware:
    """Refuse an oversized request before anything reads it.

    Django limits the non-file part of a body and DRF's JSON parser has no limit; neither limits an
    uploaded file, which is written to disk before the view (or the CSRF check) can look at it.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            length = int(request.META.get('CONTENT_LENGTH') or 0)
        except ValueError:
            length = 0   # Django reads nothing of a body whose length it cannot parse
        if length > settings.BIO_MAX_REQUEST_BYTES:
            return JsonResponse({'error': {}}, status=413)
        return self.get_response(request)


def _trusted(address, proxies):
    if not address:
        return 'unix' in proxies
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    ip = getattr(ip, 'ipv4_mapped', None) or ip
    return any(network != 'unix' and ip in network for network in proxies)


def _address(item):
    """One forwarded entry as an address. Some proxies add the port: `1.2.3.4:80`, `[2001:db8::1]:80`."""
    item = item.strip()
    if item.startswith('['):
        item = item[1:].partition(']')[0]
    elif item.count(':') == 1:
        item = item.partition(':')[0]
    return str(ipaddress.ip_address(item))


def _forwarded_client(header, proxies):
    """The right-most forwarded address that is not one of our proxies: the caller wrote what is left of it."""
    for item in reversed(header.split(',')):
        try:
            address = _address(item)
        except ValueError:
            return None
        if not _trusted(address, proxies):
            return address
    return None


class ClientAddressMiddleware:
    """Behind a listed proxy, REMOTE_ADDR becomes the caller's address. Anyone else's forwarded headers
    are ignored. With no proxy listed, nothing changes."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        proxies = settings.BIO_TRUSTED_PROXIES
        if proxies:
            if _trusted(request.META.get('REMOTE_ADDR', ''), proxies):
                client = _forwarded_client(request.META.get('HTTP_X_FORWARDED_FOR', ''), proxies)
                if client:
                    request.META['REMOTE_ADDR'] = client
            else:
                request.META.pop('HTTP_X_FORWARDED_PROTO', None)
        return self.get_response(request)


def source(request):
    """The caller's identity for rate limits: an IPv4 address, or the IPv6 /64 one subscriber usually holds."""
    address = request.META.get('REMOTE_ADDR', '')
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    if ip.version == 6:
        if ip.ipv4_mapped:
            return str(ip.ipv4_mapped)
        return f'{ipaddress.IPv6Address(int(ip) >> 64 << 64)}/64'
    return str(ip)
