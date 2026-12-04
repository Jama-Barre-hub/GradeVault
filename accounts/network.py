from ipaddress import ip_address

from django.conf import settings


def login_client_ip(request):
    """Use the ingress-supplied part of the forwarding chain when configured."""
    peer = request.META.get("REMOTE_ADDR")
    hops = settings.TRUSTED_PROXY_HOPS
    if not hops:
        return peer

    chain = request.META.get("HTTP_X_FORWARDED_FOR", "").rsplit(",", hops)
    if len(chain) < hops:
        return peer

    try:
        return str(ip_address(chain[-hops].strip()))
    except ValueError:
        return peer
