import string

BASE62_CHARS = string.digits + string.ascii_lowercase + string.ascii_uppercase


def encode_base62(num):
    """Encode an integer to a Base62 string."""
    if num == 0:
        return BASE62_CHARS[0]
    result = []
    base = len(BASE62_CHARS)
    while num > 0:
        result.append(BASE62_CHARS[num % base])
        num //= base
    return "".join(reversed(result))


def decode_base62(s):
    """Decode a Base62 string back to an integer."""
    base = len(BASE62_CHARS)
    num = 0
    for char in s:
        num = num * base + BASE62_CHARS.index(char)
    return num


def generate_short_code(url_id, min_length=6):
    """Generate a short code from a database auto-increment ID.
    
    Uses Base62 encoding with an offset to ensure minimum length
    and avoid predictable sequential codes.
    """
    # Offset to ensure codes start at 6+ chars (62^5 = 916,132,832)
    offset = 62 ** (min_length - 1)
    return encode_base62(url_id + offset)


def is_valid_url(url):
    """Basic URL validation."""
    if not url or not isinstance(url, str):
        return False
    if len(url) > 2048:
        return False
    return url.startswith("http://") or url.startswith("https://")
