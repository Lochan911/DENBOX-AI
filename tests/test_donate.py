"""Every donation QR picture must match its recorded fingerprint and decode to exactly the listed address."""
import hashlib, io, json, pathlib
import Foundation as F, Quartz as Q
from PIL import Image, ImageOps
EXPECTED = {'btc', 'usdt-tron', 'usdc-solana', 'eth-mainnet', 'sol', 'bnb', 'eth-base', 'usdc-stellar', 'usdc-arc'}
detector = Q.CIDetector.detectorOfType_context_options_('CIDetectorTypeQRCode', None, {'CIDetectorAccuracy': 'CIDetectorAccuracyHigh'})
def decode(image):
    b = io.BytesIO(); image.convert('RGB').save(b, 'PNG'); raw = b.getvalue()
    return {str(f.messageString()) for f in detector.featuresInImage_(Q.CIImage.imageWithData_(F.NSData.dataWithBytes_length_(raw, len(raw))))}
if __name__ == '__main__':
    root = pathlib.Path('donate'); data = json.loads((root / 'wallets.json').read_text())
    assert data['default'] == 'btc' and {w['id'] for w in data['wallets']} == EXPECTED
    for w in data['wallets']:
        raw = (root / w['qr']).read_bytes(); assert hashlib.sha256(raw).hexdigest() == w['sha256'], w['id']
        small = Image.open(io.BytesIO(raw)); small.thumbnail((460, 460)); assert decode(ImageOps.expand(small, 40, 'white')) == {w['address']}, w['id']
    # The app's own check, on copies in a temporary folder: tampering hides the code, unsafe links are refused.
    import os, runpy, shutil, tempfile
    here = pathlib.Path.cwd(); D = runpy.run_path(str(here / 'donate.py'))
    with tempfile.TemporaryDirectory() as t:
        shutil.copytree(here / 'donate', pathlib.Path(t) / 'donate'); os.chdir(t)
        D = runpy.run_path(str(here / 'donate.py'))
        w = D['wallet'](); assert w['id'] == 'btc' and w['verified'] and w['links'] == {'stripe': False, 'paypal': False}
        for one in data['wallets']: assert D['wallet'](one['id'])['address'] == one['address']
        # Same picture fingerprint recorded for a different address: the decode check catches it.
        d = json.loads(pathlib.Path('donate/wallets.json').read_text()); d['wallets'][0]['address'] = 'bc1qnotyouraddress000000000000000000000000'
        pathlib.Path('donate/wallets.json').write_text(json.dumps(d)); assert 'does not read back' in D['wallet']('btc')['error']
        # A swapped picture: the fingerprint check catches it.
        shutil.copy(here / 'donate' / 'wallets.json', 'donate/wallets.json'); shutil.copy('donate/qr/eth-mainnet.jpeg', 'donate/qr/btc.jpeg')
        assert 'fingerprint' in D['wallet']('btc')['error']
        # Payment links: only the owner's https Stripe/PayPal pages, never other hosts.
        try: D['link_for']('stripe'); raise SystemExit('unset link opened')
        except ValueError: pass
        pathlib.Path('donate/payment-links.json').write_text(json.dumps({'stripe': 'https://evil.example/buy.stripe.com', 'paypal': 'http://www.paypal.com/donate'}))
        assert D['links']() == {}
        pathlib.Path('donate/payment-links.json').write_text(json.dumps({'stripe': 'https://buy.stripe.com/test_abc?prefilled_amount=99', 'paypal': 'https://www.paypal.com/donate/?hosted_button_id=TEST'}))
        assert D['link_for']('stripe', 10) == 'https://buy.stripe.com/test_abc?prefilled_amount=1000' and D['link_for']('stripe', 7).endswith('=99')
        assert D['link_for']('paypal', 10) == 'https://www.paypal.com/donate/?hosted_button_id=TEST' and D['links_status']() == {'stripe': True, 'paypal': True}
        os.chdir(here)
    print('PASS nine donation QR codes match their addresses and fingerprints; tampering hides a code; only owner Stripe/PayPal links open')
