"""Buy me a beer: the owner's own receiving addresses and payment links, checked before anything is shown.

Nothing here moves money. Crypto is a QR code and an address the supporter copies into their own wallet.
Card, Apple Pay and PayPal open the owner's own hosted Stripe or PayPal page in the browser; the app never
sees card numbers, never holds keys or secrets, and never reports a payment as completed.
"""
import base64, hashlib, io, json, pathlib, urllib.parse

ROOT = pathlib.Path('donate')
PRESETS = (3, 5, 10, 25, 50)
# Only these hosts can be opened, so an edited settings file cannot send supporters somewhere else.
HOSTS = {'stripe': ('buy.stripe.com', 'donate.stripe.com'), 'paypal': ('www.paypal.com', 'paypal.me', 'www.paypal.me')}


def decode(raw):
    """Reads a QR picture with Apple's own detector. Returns the set of texts found in it."""
    import Foundation as F, Quartz as Q
    from PIL import Image, ImageOps
    image = Image.open(io.BytesIO(raw)); image.thumbnail((460, 460)); image = ImageOps.expand(image.convert('RGB'), 40, 'white')
    b = io.BytesIO(); image.save(b, 'PNG'); data = b.getvalue()
    detector = Q.CIDetector.detectorOfType_context_options_('CIDetectorTypeQRCode', None, {'CIDetectorAccuracy': 'CIDetectorAccuracyHigh'})
    return {str(f.messageString()) for f in detector.featuresInImage_(Q.CIImage.imageWithData_(F.NSData.dataWithBytes_length_(data, len(data))))}


def wallets():
    return json.loads((ROOT / 'wallets.json').read_text())


def wallet(which=None):
    """One receiving option, shown only if its picture is the recorded one AND decodes to exactly the listed address."""
    data = wallets(); w = next((w for w in data['wallets'] if w['id'] == (which or data['default'])), None)
    if not w: return None
    raw = (ROOT / w['qr']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != w['sha256']:
        return dict(error='The QR picture does not match its recorded fingerprint, so it is not shown.')
    found = decode(raw)
    if found != {w['address']}:
        return dict(error='The QR picture does not read back as the listed address, so it is not shown.')
    return dict(id=w['id'], asset=w['asset'], network=w['network'], address=w['address'], verified=True,
                image='data:image/jpeg;base64,' + base64.b64encode(raw).decode(),
                options=[[v['id'], v['asset'], v['network']] for v in data['wallets']], links=links_status(), presets=PRESETS)


def links():
    """The owner's own payment links, from donate/payment-links.json. Missing or unsafe links are treated as not set up."""
    try: raw = json.loads((ROOT / 'payment-links.json').read_text())
    except (OSError, ValueError): return {}
    out = {}
    for kind, hosts in HOSTS.items():
        url = str(raw.get(kind) or '').strip(); u = urllib.parse.urlsplit(url)
        if u.scheme == 'https' and u.hostname in hosts and not u.username and not u.password and not u.port and len(url) < 400:
            out[kind] = url
    return out


def links_status():
    found = links(); return {k: k in found for k in HOSTS}


def link_for(kind, amount=None):
    """The address to open for a card or PayPal tip. Stripe pay-what-you-want links take a suggested amount."""
    url = links().get(kind)
    if not url: raise ValueError('This payment method is not set up.')
    if kind == 'stripe' and amount in PRESETS:
        u = urllib.parse.urlsplit(url); q = [p for p in urllib.parse.parse_qsl(u.query) if p[0] != 'prefilled_amount']
        url = urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode(q + [('prefilled_amount', str(amount * 100))])))
    return url
