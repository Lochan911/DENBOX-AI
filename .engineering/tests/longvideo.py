"""A made-up 24-minute video through the real coordinator, Whisper and Qwen4: before and after. Run by longvideo.zsh in a disposable folder.
What the questions ask for lies where three evenly spread pictures and ten minutes of sound do not reach."""
import json, os, pathlib, re, subprocess, sys, time
from PIL import Image, ImageDraw, ImageFont
P = pathlib.Path; FF = str(next(P('.').glob('.venv/lib/python*/site-packages/imageio_ffmpeg/binaries/ffmpeg-*')).absolute()); level = sys.argv[1]; F = lambda s: ImageFont.load_default(s)
if level == 'parts':   # 70 minutes, 84 slides, speech throughout: does not fit into one look
    level = 'Thorough'; names = 'Basil,Cactus,Fern,Tulip,Rose,Daisy,Lily,Orchid,Ivy,Mint,Sage,Thyme'.split(','); talk = []; slides = []
    for k in range(84):
        im = Image.new('RGB', (960, 540), ['#f4f1ea', '#e7eef5', '#eef5e7', '#f5e7ee'][k % 4]); d = ImageDraw.Draw(im); d.text((60, 60), 'Shelf %d: %s' % (k + 1, names[k % 12]), fill='black', font=F(48)); d.text((60, 200), 'Price tag: %d euro' % (7 + k * 13 % 90), fill='#333', font=F(40)); im.save('s%02d.png' % k); slides.append("file 's%02d.png'\nduration 50\n" % k)
        talk.append('Now we are at shelf number %d with the %s. ' % (k + 1, names[k % 12]) + 'It likes a bright place, loose soil and a little water in the morning. Turn the pot once a week so that it grows evenly, and cut off dry leaves with clean scissors. In winter it needs less water and no fertiliser at all. ' + ('Listen closely, the secret word of this tour is marigold. ' if k == 52 else '') + '[[slnc 20000]]')
    P('list.txt').write_text(''.join(slides) + "file 's83.png'\n"); P('talk.txt').write_text('\n'.join(talk)); subprocess.run(['/usr/bin/say', '-r', '185', '-o', 'talk.aiff', '-f', 'talk.txt'], check=True)
    subprocess.run([FF, '-loglevel', 'error', '-f', 'concat', '-i', 'list.txt', '-i', 'talk.aiff', '-af', 'apad', '-t', '4200', '-r', '5', '-pix_fmt', 'yuv420p', '-y', 'long.mp4'], check=True)
    QUESTIONS = (('What is the price tag on shelf 61, and when is it shown?', r'\b67\b'), ('What is the secret word of the tour and when is it said?', r'(?i)marigold'), ('Which plant is on the very last shelf?', r'(?i)thyme'))
else: QUESTIONS = None
if not P('long.mp4').exists():
    T = 1440; slides = []
    for k in range(24):
        im = Image.new('RGB', (960, 540), ['#f4f1ea', '#e7eef5', '#eef5e7', '#f5e7ee'][k % 4]); d = ImageDraw.Draw(im); d.text((60, 60), 'Garden course, chapter %d' % (k + 1), fill='black', font=F(44)); d.text((60, 200), ['Soil', 'Seeds', 'Water', 'Tools', 'Light', 'Compost'][k % 6] + ' basics', fill='#333', font=F(36)); im.save('s%02d.png' % k); slides.append(("s%02d.png" % k, 60))
    im = Image.new('RGB', (960, 540), '#8a1c1c'); d = ImageDraw.Draw(im); d.text((60, 160), 'Recall notice', fill='white', font=F(60)); d.text((60, 280), 'Lot number KX-4821', fill='white', font=F(60)); im.save('flash.png')
    slides[16:17] = [('s16.png', 22), ('flash.png', 4), ('s16.png', 34)]   # shown for four seconds at 16:22
    P('list.txt').write_text(''.join("file '%s'\nduration %d\n" % s for s in slides) + "file 's23.png'\n"); said = {30: 'Welcome to the garden course.', 400: 'Always water in the early morning.', 1150: 'One more thing. The plant sale has moved from Saturday to the nineteenth of March.', 1380: 'Thank you for watching, and goodbye.'}
    for at, text in said.items(): subprocess.run(['/usr/bin/say', '-o', 'v%d.aiff' % at, text], check=True)
    ins = [x for at in said for x in ('-i', 'v%d.aiff' % at)]; mix = ''.join('[%d:a]adelay=%d:all=1[a%d];' % (n + 1, at * 1000, n) for n, at in enumerate(said)) + ''.join('[a%d]' % n for n in range(len(said))) + 'amix=inputs=%d:normalize=0,apad[a]' % len(said)
    subprocess.run([FF, '-loglevel', 'error', '-f', 'concat', '-i', 'list.txt', *ins, '-filter_complex', mix, '-map', '0:v', '-map', '[a]', '-t', str(T), '-r', '10', '-pix_fmt', 'yuv420p', '-y', 'long.mp4'], check=True)
bad = 0
for q, want in QUESTIONS or (('What is the lot number in the recall notice, and at what time is it shown?', r'4821'), ('To which date was the plant sale moved, and when in the video is that said?', r'(?i)19|nineteenth'), ('What is shown in the last two minutes?', r'(?is)chapter 23.*chapter 24|chapters? 23 (and|to|–|-) 24')):
    env = {**os.environ, 'HARBOR_ATTACH': json.dumps([dict(path='long.mp4', name='course.mp4', kind='sound')]), 'HARBOR_VIDEO': level, 'HARBOR_DEPTH': 'Quick'}; began = time.time()
    out = subprocess.run(['./denbox-runtime/bin/python3', '-I', 'coordinator.py'], input=json.dumps([1, q, []]) + '\n', stdout=-1, stderr=subprocess.DEVNULL, text=True, env=env).stdout; rows = [json.loads(l) for l in out.splitlines() if l.startswith('{')]
    answer = next((r['answer'] for r in rows if 'answer' in r), 'NO ANSWER'); ok = bool(re.search(want, answer)); bad += not ok; states = list(dict.fromkeys(r['status'] for r in rows if 'status' in r and 'Generating' not in r['status']))
    print(('RIGHT ' if ok else 'WRONG ') + q + ' (%.0f s)\n   ' % (time.time() - began) + answer.replace('\n', '\n   ')); print('   [' + ' | '.join(states)[:700] + ']' if q.startswith('What is the') else '', flush=True)
print('%d of 3 right, %s; left behind: %s' % (3 - bad, level, P('watching').exists()))
