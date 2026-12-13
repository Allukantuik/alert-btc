"""
Alert harga BTC ke Discord (jalan di GitHub Actions, gratis).

- Ngecek candle 1 menit BTC/USD dari API publik Kraken.
- Kalau harga target tersentuh dalam 30 menit terakhir -> kirim pesan ke Discord.
- Tiap target cuma dikirim SEKALI (dicatat di file alerts_done.txt).

Atur target lewat variabel TARGETS di workflow, contoh: "48807,46500,50000"
"""

import json
import os
import sys
import time
import urllib.request

PAIR      = os.environ.get("PAIR", "XBTUSD")
NAMA      = os.environ.get("NAMA", "BTCUSD")
TARGETS   = os.environ.get("TARGETS", "")
WEBHOOK   = os.environ.get("DISCORD_WEBHOOK", "").strip()
LOOKBACK  = int(os.environ.get("LOOKBACK_MIN", "30"))
DONE_FILE = "alerts_done.txt"
WIB       = 7 * 3600


def ambil_candle_1m():
    url = f"https://api.kraken.com/0/public/OHLC?pair={PAIR}&interval=1"
    req = urllib.request.Request(url, headers={"User-Agent": "price-alert-bot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("error"):
        raise RuntimeError(f"Kraken error: {data['error']}")
    key = [k for k in data["result"] if k != "last"][0]
    return [{"t": int(x[0]), "h": float(x[2]), "l": float(x[3]), "c": float(x[4])}
            for x in data["result"][key]]


def baca_done():
    if not os.path.exists(DONE_FILE):
        return set()
    with open(DONE_FILE) as f:
        return {line.strip() for line in f if line.strip()}


def simpan_done(done):
    with open(DONE_FILE, "w") as f:
        f.write("\n".join(sorted(done)) + "\n")


def kirim_discord(teks):
    if not WEBHOOK:
        print("DISCORD_WEBHOOK belum diisi. Pesan:\n" + teks)
        return
    body = json.dumps({"content": teks}).encode()
    req = urllib.request.Request(WEBHOOK, data=body, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "price-alert-bot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        if r.status not in (200, 204):
            raise RuntimeError(f"Discord balas status {r.status}")
    print("Pesan terkirim ke Discord.")


def jam_wib(ts):
    return time.strftime("%d-%m-%Y %H:%M WIB", time.gmtime(ts + WIB))


def main():
    targets = []
    for x in TARGETS.replace(" ", "").split(","):
        if x:
            targets.append(float(x))
    if not targets:
        print("TARGETS kosong, tidak ada yang dicek.")
        return

    candles = ambil_candle_1m()
    batas = time.time() - LOOKBACK * 60
    recent = [c for c in candles if c["t"] >= batas]
    if not recent:
        raise RuntimeError("Tidak ada data candle terbaru.")
    now_price = candles[-1]["c"]

    done = baca_done()
    baru = False
    for tg in targets:
        kunci = f"{tg:g}"
        if kunci in done:
            print(f"Target {kunci} sudah pernah dikirim, dilewati.")
            continue
        kena = next((c for c in recent if c["l"] <= tg <= c["h"]), None)
        if kena:
            kirim_discord(
                f"🔔 **{NAMA} menyentuh {tg:,.2f}**\n"
                f"Waktu: {jam_wib(kena['t'])}\n"
                f"Harga sekarang: {now_price:,.2f}\n"
                f"_Harga dari Kraken, bisa beda sedikit dari broker._"
            )
            done.add(kunci)
            baru = True
        else:
            print(f"Target {kunci} belum tersentuh. Harga sekarang {now_price:,.2f}.")

    if baru:
        simpan_done(done)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)
