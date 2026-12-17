"""Whisper for recordings of any length. Reads 16 kHz 16-bit sound on stdin, writes JSON lines with times. Saves nothing.

Silence longer than a second is taken out before a stretch is transcribed, because Whisper writes sentences nobody said when it hears
nothing. A map from the shortened sound back to the recording keeps the times right."""
import json, signal, sys
import numpy as np

RATE, STEP = 16000, 1600          # a tenth of a second
CHUNK = 300                       # seconds at a time
QUIET = 10 ** (-50 / 20)


def voiced(x):
    """Stretches with sound as (first, last) sample, with short pauses kept."""
    n = len(x) // STEP
    if not n:
        return []
    loud = np.sqrt((x[:n * STEP].reshape(n, STEP) ** 2).mean(1)) > QUIET
    out = []
    for k in np.flatnonzero(loud):
        if out and k - out[-1][1] <= 10:
            out[-1][1] = k + 1
        else:
            out.append([k, k + 1])
    return [(max(0, a - 2) * STEP, min(n, b + 2) * STEP) for a, b in out]


def cut(x):
    """Where to end this stretch: the quietest tenth of a second in its last 20 seconds, so that no word is split."""
    tail = x[-20 * RATE:]
    n = len(tail) // STEP
    return len(x) - len(tail) + int((tail[:n * STEP].reshape(n, STEP) ** 2).mean(1).argmin()) * STEP + STEP // 2


def back(t, kept):
    """A time in the shortened sound as a time in the stretch."""
    for a, b in kept:
        if t <= (b - a) / RATE:
            return a / RATE + t
        t -= (b - a) / RATE
    return kept[-1][1] / RATE if kept else 0.0


def good(s):
    return not (s['no_speech_prob'] > .6 and s['avg_logprob'] < -.5) and s['avg_logprob'] > -1.2 and s['compression_ratio'] < 2.6 and any(c.isalnum() for c in s['text'])


class Stuck(Exception):
    pass


def within(seconds, f, *a, **k):
    def late(*_):
        raise Stuck
    old = signal.signal(signal.SIGALRM, late)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        return f(*a, **k)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)


def patient(hear, x, least=60.0):
    """(segments, stretches nobody could hear). Whisper tries hard passages again with chance in it, and once in a while that never ends
    (seen on 15 December 2026). Then the stretch is done again in short pieces without chance, each with its own time limit."""
    try:
        return within(max(least, len(x) / RATE), hear, x), []
    except Stuck:
        pass
    out, lost = [], []
    for k in range(0, len(x), 28 * RATE):
        piece, at = x[k:k + 28 * RATE], k / RATE
        try:
            out += [dict(s, start=s['start'] + at, end=s['end'] + at) for s in within(least / 2, hear, piece, temperature=0.0)]
        except Stuck:
            lost.append((at, at + len(piece) / RATE))
    return out, lost


def run(read, hear, tell):
    rest, start = np.zeros(0, np.float32), 0.0
    while True:
        raw = read(CHUNK * RATE * 2)
        x = np.concatenate([rest, np.frombuffer(raw[:len(raw) // 2 * 2], np.int16).astype(np.float32) / 32768])
        last = len(raw) < CHUNK * RATE * 2
        here = len(x) if last else cut(x)
        piece, rest = x[:here], x[here:]
        kept = voiced(piece)
        said, lost = [], []
        if sum(b - a for a, b in kept) >= RATE // 5:
            segments, gaps = patient(hear, np.concatenate([piece[a:b] for a, b in kept]))
            lost = [(round(start + back(a, kept), 2), round(start + back(b, kept), 2)) for a, b in gaps]
            for s in segments:
                if good(s):
                    said.append((round(start + back(s['start'], kept), 2), round(start + back(s['end'], kept), 2), s['text'].strip()))
        start += here / RATE
        tell(dict(said=said, at=round(start, 2), end=last, **({'lost': lost} if lost else {})))
        if last:
            return


if __name__ == '__main__':
    def hear(x, **k):
        import mlx_whisper
        return mlx_whisper.transcribe(x, path_or_hf_repo='./whisper', condition_on_previous_text=False, verbose=None, **k)['segments']
    run(sys.stdin.buffer.read, hear, lambda v: print(json.dumps(v), flush=True))
