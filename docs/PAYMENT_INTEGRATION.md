# Buy me a beer — payment integration (2026-12-14)

Status: **crypto works; card, Apple Pay and PayPal are built but OFF until the owner supplies their own links.** No real transaction was made during development.

## What the app does
| Method | How | State |
|---|---|---|
| 9 crypto options (BTC default, USDT-TRON, USDC-Solana, ETH, SOL, BNB, ETH-Base, USDC-Stellar, USDC-Arc) | Shows the owner's QR and address; the supporter pays from their own wallet | Working |
| Card / Apple Pay | Opens the owner's own Stripe Payment Link in the browser, with `prefilled_amount` for $3/$5/$10/$25/$50 (needs a "customers choose what to pay" link) | Off: needs `donate/payment-links.json` → `"stripe"` |
| PayPal | Opens the owner's own PayPal donate page; amount chosen on PayPal | Off: needs `"paypal"` |

`donate/payment-links.json` (owner creates it): `{"stripe": "https://buy.stripe.com/…", "paypal": "https://www.paypal.com/donate/?hosted_button_id=…"}`. Only https links on buy.stripe.com, donate.stripe.com, www.paypal.com, paypal.me are accepted; anything else is ignored.

## Safety rules enforced in code (donate.py, release.py)
- Addresses come only from `donate/wallets.json`; nothing generates or edits them. QR pictures are the owner's originals.
- Each time a code is shown: SHA-256 of the picture must match, **and** Apple's QR detector must decode it to exactly the listed address. Either mismatch → no code is shown (tested by swapping a picture and by changing an address).
- "Copied" appears only after the clipboard is read back and equals the address.
- No card data, keys or secrets in the app; Stripe/PayPal handle payment on their own pages. The app never says a payment succeeded; it says it cannot see the outcome.
- No pressure wording, no forced or recurring prompts; the page says the app works fully without paying.

## On-ramp research (not implemented)
Ordinary consumer on-ramps send crypto to **the buyer's own wallet**. Stripe's Onramp terms require users to have their own wallet, and its API has an error for a wallet that does not belong to the customer. MoonPay's widget can prefill `walletAddress` only with a signed URL from a partner account. Neither is a way to pay a third party (the developer) without a merchant agreement. So no on-ramp is offered. A compliant alternative is Stripe's stablecoin acceptance through a Payment Link (settles to the owner's Stripe balance). It can be switched on in the owner's Stripe dashboard and needs no app change beyond the Stripe link above.

## Needed from the owner
1. Stripe account → Payment Link with "customers choose what to pay" (optionally enable Apple Pay / stablecoins) → paste URL.
2. PayPal business donate button → paste URL.
3. Test with Stripe test mode (`buy.stripe.com/test_…`) before the live link.

## Reviewed against the code, 2026-12-15 (branch claude/sup-01)
- Confirmed in `donate.py`: nine wallets in `donate/wallets.json`, BTC the default; preset amounts 3, 5, 10, 25, 50; `prefilled_amount` in cents; picture fingerprint and QR decode-back both required. `tests/test_donate.py` passes.
- Correction: the accepted link hosts are buy.stripe.com, donate.stripe.com, www.paypal.com, paypal.me and also www.paypal.me.
- Still true: card, Apple Pay and PayPal are off because no `donate/payment-links.json` exists. No test-mode payment was made; that needs the owner's Stripe test link. This gate stays open.
