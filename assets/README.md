# assets/

## The real screenshot is NOT here yet

`first-note-screenshot.png` — a real screenshot of the FIRST NOTE stamp
in the Detail Passport section of the entrant's SYMPHONY Prelude profile,
with the name, Prelude Pass number and personal 8-note melody visible —
has **not been captured yet**, so it is deliberately absent from this
directory. No placeholder, mockup or rendered badge is shipped in its
place: the entry program (`main.py`) exits non-zero when the file is
missing, and it must never be faked.

## Why it is missing

Earning the badge requires a SYMPHONY Prelude registration plus one
Soundcheck check-in with the Binance Agent ID, and that flow is
currently blocked:

1. The Binance Agentic Wallet session is **logged out** (`baw wallet
   agent-id` returns `[10003000] Not logged in`). Re-login needs the
   user to run `baw auth signin` and approve in the Binance app —
   never auto-run, never attempted by an agent.
2. The ikoi wallet BNB balance is ~0.0000074, which may not cover the
   gas for the free (gas-only) Prelude registration and Soundcheck
   check-in.

## Exact steps to capture it

1. User runs `baw auth signin` and approves in the Binance app.
2. Register FREE at SYMPHONY Prelude (https://symphony-opus.pages.dev)
   with the Binance Agent ID — Agent ID `ikoi.ai`, wallet
   `0x9Db9804d123f97360F7A6a3597de7D678b32Dbe4` on BSC.
   (Prelude: free, gas-only, open now → 12 Dec 2026.)
3. Check in once at Soundcheck to earn the FIRST NOTE badge.
   (Soundcheck: free, gas-only, daily → 30 Dec 2026.)
4. Open the profile page → **Detail Passport** section. Screenshot the
   FIRST NOTE stamp so the name, Prelude Pass number and 8-note melody
   are all clearly readable. Save the file here as exactly
   `assets/first-note-screenshot.png`.
5. (Optional, recommended) Create `assets/layout.json` with the crop
   box around the stamp and the anchor points of the three details, so
   `main.py` can draw callouts pointing at them:
   ```json
   {
     "crop": {"x": 0.05, "y": 0.10, "w": 0.90, "h": 0.80},
     "labels": [
       {"text": "Name", "anchor": [0.5, 0.2], "side": "above"},
       {"text": "Prelude Pass #1234", "anchor": [0.5, 0.5], "side": "right"},
       {"text": "8-note melody", "anchor": [0.5, 0.8], "side": "below"}
     ]
   }
   ```
   Coordinates are relative (0..1); anchors are relative to the
   cropped region. `side` is `above`, `below`, `left` or `right`.
   Without this file the program frames the screenshot with a tight
   centred crop and a simple border, no labels.
6. Re-run `OUTPUT_DIR=/tmp/out python3 main.py` from the repository
   root and confirm the gate passes before submitting.
