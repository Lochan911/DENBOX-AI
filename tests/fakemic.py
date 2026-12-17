"""Stands in for the microphone helper in tests: silence while starting, then an ordinary room with a fan, plus any sound placed in mic/. No real microphone is used."""
import json, pathlib, socket, struct, sys, time, wave
import numpy as np
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); P = pathlib.Path; rng = np.random.default_rng(1)
def send(k, d): s.sendall(k + struct.pack('>I', len(d)) + d)
mode = P('mic/mode').read_text() if P('mic/mode').exists() else 'listening'
send(b'J', json.dumps(dict(status='asking' if mode == 'denied' else mode)).encode())
if mode == 'denied': time.sleep(.5); send(b'J', b'{"status":"denied"}'); sys.exit()
queue, began, sent = np.zeros(0, np.int16), time.time(), 0
try:
    while True:
        for f in sorted(P('mic').glob('*.wav')):
            with wave.open(str(f)) as w: queue = np.concatenate([queue, np.frombuffer(w.readframes(w.getnframes()), np.int16)])
            f.unlink()
        room = rng.normal(0, float(P('mic/room').read_text()) if P('mic/room').exists() else 90, 1600) * (sent > 3); part, queue = queue[:1600], queue[1600:]; room[:len(part)] += part
        send(b'A', room.clip(-32768, 32767).astype(np.int16).tobytes()); sent += 1
        time.sleep(max(0, began + sent * .1 - time.time()))
except OSError: pass
