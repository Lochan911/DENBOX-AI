"""Dexter-1 on DRAWN screens: where does it aim, does it click there, how long does a step take. Its own client, which moves the real mouse, is never started.
Run inside a sandbox without network (see dexter.zsh)."""
import io, json, os, pathlib, random, statistics, sys, time
L = pathlib.Path(sys.argv[1]).resolve(); N = int(sys.argv[2])
for p in ('server', 'interfaces'): sys.path.insert(0, str(L / 'code/src' / p))
import mlx.core as mx
from PIL import Image, ImageDraw, ImageFont
from dexter_model.episode import PixelSize, format_task_prompt
from dexter_server.mlx_runner import MlxRunner
from dexter_server.session import ConnectionState, JpegFrame, Observation
W, H = 1280, 800; F = lambda s: ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', s)
began = time.time(); r = MlxRunner.load(L / 'weights', mx.float16, (PixelSize(W, H),)); print('loaded in %.1f s' % (time.time() - began), flush=True)
WORDS = 'Save,Cancel,Open,Share,Export,Archive,Print,Rename,Reply,Forward,Search,Settings,Help,Close,Upload,Copy'.split(',')
ICONS = dict(sun='orange sun', heart='red heart', star='yellow star', triangle='green triangle', moon='blue moon', cross='black cross', ring='purple ring', square='brown square')
def icon(d, n, x, y):
    import math
    c = (x + 15, y + 15)
    if n == 'sun': d.ellipse((x + 7, y + 7, x + 23, y + 23), fill='orange'); [d.line((c[0] + 10 * math.cos(a), c[1] + 10 * math.sin(a), c[0] + 15 * math.cos(a), c[1] + 15 * math.sin(a)), fill='orange', width=2) for a in [k * math.pi / 4 for k in range(8)]]
    if n == 'heart': d.ellipse((x + 2, y + 4, x + 16, y + 18), fill='red'); d.ellipse((x + 14, y + 4, x + 28, y + 18), fill='red'); d.polygon([(x + 3, y + 14), (x + 27, y + 14), (x + 15, y + 28)], fill='red')
    if n == 'star': d.polygon([(c[0] + (14 if k % 2 == 0 else 6) * math.sin(k * math.pi / 5), c[1] - (14 if k % 2 == 0 else 6) * math.cos(k * math.pi / 5)) for k in range(10)], fill='#e6b800')
    if n == 'triangle': d.polygon([(x + 15, y + 3), (x + 28, y + 27), (x + 2, y + 27)], fill='green')
    if n == 'moon': d.ellipse((x + 3, y + 3, x + 27, y + 27), fill='#2050c0'); d.ellipse((x + 11, y + 1, x + 33, y + 23), fill='white')
    if n == 'cross': d.line((x + 5, y + 5, x + 25, y + 25), fill='black', width=4); d.line((x + 25, y + 5, x + 5, y + 25), fill='black', width=4)
    if n == 'ring': d.ellipse((x + 3, y + 3, x + 27, y + 27), outline='purple', width=5)
    if n == 'square': d.rectangle((x + 4, y + 4, x + 26, y + 26), fill='#7b4a12')
def screen(rng, kind):
    if kind == 'icon':
        im, boxes = Image.new('RGB', (W, H), '#e9ebee'), {}; d = ImageDraw.Draw(im); d.rectangle((90, 60, 1190, 740), fill='white', outline='#bbb'); names = rng.sample(list(ICONS), 8)
        for i, n in enumerate(names): x, y = 150 + (i % 4) * 255 + rng.randrange(0, 120), 160 + (i // 4) * 260 + rng.randrange(0, 160); icon(d, n, x, y); boxes[n] = (x, y, x + 30, y + 30)
        return im, boxes, rng.choice(names)
    im = Image.new('RGB', (W, H), '#e9ebee'); d = ImageDraw.Draw(im); d.rectangle((90, 60, 1190, 740), fill='white', outline='#bbb'); d.rectangle((90, 60, 1190, 96), fill='#dcdcdc'); d.text((600, 68), 'Workshop', fill='black', font=F(17)); boxes = {}
    names = rng.sample(WORDS, 8)
    for i, n in enumerate(names):
        x, y = 140 + (i % 4) * 255 + rng.randrange(0, 60), 160 + (i // 4) * 260 + rng.randrange(0, 120); w, h = (110, 34) if kind == 'button' else (26, 26)
        if kind == 'button': d.rounded_rectangle((x, y, x + w, y + h), 7, fill='#2b6cb0'); d.text((x + 14, y + 8), n, fill='white', font=F(16))
        else: d.rectangle((x, y, x + w, y + h), outline='#333', width=2, fill='white'); d.text((x + 36, y + 4), n, fill='black', font=F(16))
        boxes[n] = (x, y, x + w, y + h)
    return im, boxes, rng.choice(names)
def cursor(im, x, y):
    im = im.copy(); d = ImageDraw.Draw(im); d.polygon([(x, y), (x, y + 17), (x + 4, y + 13), (x + 7, y + 19), (x + 10, y + 18), (x + 7, y + 12), (x + 12, y + 12)], fill='black', outline='white'); b = io.BytesIO(); im.save(b, 'JPEG', quality=90); return JpegFrame.read(b.getvalue())
inside = lambda b, x, y: b[0] <= x <= b[2] and b[1] <= y <= b[3]
ms, rng, total, asked = [], random.Random(7), {}, []
for kind in ('button', 'tick box', 'icon', 'absent'):
    aim = hit = wrong = none = quit_ = 0; steps = []
    for k in range(N):
        im, boxes, name = screen(rng, 'button' if kind == 'absent' else kind)
        if kind == 'absent': name = rng.choice([w for w in WORDS if w not in boxes])
        ask = 'Click the %s' % (ICONS[name] if kind == 'icon' else '"%s" %s' % (name, 'button' if kind == 'absent' else kind))
        if len(sys.argv) > 3: im.save(pathlib.Path(sys.argv[3]) / ('%s-%02d.png' % (kind.replace(' ', ''), k))); asked.append(dict(file='%s-%02d.png' % (kind.replace(' ', ''), k), kind=kind, ask=ask, box=boxes.get(name)))
        c = ConnectionState(r.checkpoint, format_task_prompt(ask, 'pc', W, H)); c.begin('s'); row = [.5, .5] + [0.0] * (r.checkpoint.action_dim - 2); f = 0; result = None
        for i in range(8): c.observe(Observation('s', cursor(im, row[0] * W, row[1] * H), list(row), f, f / 30, False)); f += 1
        gave_up = False
        for step in range(14):
            c.request_pending = True; t = time.perf_counter(); out = r.run(c.take_call().fire); ms.append((time.perf_counter() - t) * 1000)
            if step == 0: px, py = out.pointer_xy; first = (px * W, py * H); aim += name in boxes and inside(boxes[name], *first)
            if out.task_status[2] >= .9: gave_up = True; break   # its own threshold for 'impossible'
            if k == 0 and step < 2 and name in boxes: print(kind, name, [round(v / s, 3) for v, s in zip(boxes[name], (W, H, W, H))], 'pointer', [round(v, 3) for v in out.pointer_xy], 'status', [round(v, 2) for v in out.task_status], 'rows', [[round(float(v), 2) for v in a] for a in out.actions], flush=True)
            for a in out.actions.tolist():
                row = [min(1, max(0, a[0])), min(1, max(0, a[1]))] + [1.0 if v > .5 else 0.0 for v in a[2:4]] + a[4:]
                if row[2] and result is None: result = next((n for n, b in boxes.items() if inside(b, row[0] * W, row[1] * H)), 'empty place')
                c.observe(Observation('s', cursor(im, row[0] * W, row[1] * H), list(row), f, f / 30, False)); f += 1
            if result: steps.append(step + 1); break
        hit += result == name; quit_ += gave_up; none += result is None; wrong += result not in (name, None)
    total[kind] = dict(tries=N, first_aim_inside=aim, clicked_right=hit, clicked_wrong=wrong, no_click=none, said_impossible=quit_, median_steps=statistics.median(steps) if steps else None)
ms = ms[1:]; print(json.dumps(dict(results=total, step_ms=dict(median=round(statistics.median(ms)), p95=round(sorted(ms)[int(len(ms) * .95)]), calls=len(ms)), peak_gb=round(mx.get_peak_memory() / 1e9, 2))))
if asked: (pathlib.Path(sys.argv[3]) / 'asked.json').write_text(json.dumps(asked))
