"""Which addresses a speaker may have: an IP address inside the home network, never the internet and never this
container. A name is refused, so a name cannot be pointed somewhere else after it was checked."""
import ipaddress
import re
from urllib.parse import urlsplit


class AddressError(ValueError):
    pass


def home_ip(text, loopback=False):
    """The IP address in text if it is a home network address (private or link-local), else an error in plain words."""
    try:
        ip = ipaddress.ip_address(str(text or "").strip())
    except ValueError:
        raise AddressError("Give the speaker's IP address, such as 192.168.1.40. A name does not work.") from None
    if ip.is_loopback and loopback:
        return str(ip)
    if ip.is_loopback or ip.is_unspecified or ip.is_multicast or not (ip.is_private or ip.is_link_local):
        raise AddressError("That address is not inside your home network. A speaker has an address such as 192.168.1.40.")
    return str(ip)


def split(text, default_port, loopback=False):
    """'192.168.1.40' or '192.168.1.40:1400' or 'http://192.168.1.40:1400/desc.xml' -> (ip, port, path or '')."""
    t = str(text or "").strip()
    if not t:
        raise AddressError("Give the speaker's IP address.")
    u = urlsplit(t if "://" in t else "//" + t)
    if u.scheme not in ("", "http"):
        raise AddressError("A speaker address starts with http:// or has no start at all.")
    try:
        port = u.port or default_port
    except ValueError:
        raise AddressError("The port must be a number from 1 to 65535.") from None
    return home_ip(u.hostname, loopback), port, (u.path or "") + (("?" + u.query) if u.query else "")


def safe_name(text, default="Speaker"):
    return re.sub(r"[\x00-\x1f<>]", "", str(text or "")).strip()[:60] or default
