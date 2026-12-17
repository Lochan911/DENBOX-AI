"""Whisper for live voice. Reads length-prefixed 16 kHz 16-bit sound on stdin, writes one JSON line per turn. Saves nothing."""
import fcntl, json, struct, sys
import numpy as np


def keep(result):
    """Joins what was really said. Whisper tends to invent short phrases in noise; those segments score badly."""
    good = [s for s in result.get('segments', []) if not (s['no_speech_prob'] > .6 and s['avg_logprob'] < -.5) and s['avg_logprob'] > -1.2 and s['compression_ratio'] < 2.6]
    text = ' '.join(s['text'].strip() for s in good).strip()
    return text if any(c.isalnum() for c in text) else ''


if __name__ == '__main__':
    import mlx_whisper
    gate = open('gpu.lock', 'w')
    while head := sys.stdin.buffer.read(4):
        sound = np.frombuffer(sys.stdin.buffer.read(struct.unpack('>I', head)[0]), np.int16).astype(np.float32) / 32768
        fcntl.flock(gate, fcntl.LOCK_EX)
        try:
            text = keep(mlx_whisper.transcribe(sound, path_or_hf_repo='./whisper', condition_on_previous_text=False, verbose=None))
        finally:
            fcntl.flock(gate, fcntl.LOCK_UN)
        print(json.dumps(dict(text=text)), flush=True)
