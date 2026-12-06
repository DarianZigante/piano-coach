# Browser check: the music scrolls with the player, and the keyboard can be hidden.
# Usage: python3 probe/scroll.py <url> <wav of "Minuet in G"> <seconds> <shot dir>
import sys, time, json, os
from playwright.sync_api import sync_playwright
url, wav, secs, shots = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
fails = []
def check(name, ok, extra=''):
    print(('PASS ' if ok else 'FAIL ') + name + (' :: ' + str(extra)[:300] if extra and not ok else ''))
    if not ok: fails.append(name)
POS = "(function(){var c=PianoCoach.osmd.cursor.cursorElement.getBoundingClientRect(),w=document.getElementById('scoreWrap');var r=w.getBoundingClientRect();return {top:Math.round(c.top-r.top),bottom:Math.round(c.bottom-r.top),view:w.clientHeight,scroll:Math.round(w.scrollTop),room:Math.round(w.scrollHeight-w.clientHeight-w.scrollTop),cur:PianoCoach.cur,listening:PianoCoach.listening}})()"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required',
        '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--use-file-for-fake-audio-capture=' + wav + '%noloop'])
    ctx = b.new_context(viewport={'width': 1280, 'height': 640}, permissions=['microphone'])
    pg = ctx.new_page(); logs = []
    pg.on('pageerror', lambda e: logs.append(str(e)))
    pg.goto(url); pg.wait_for_selector('#groups .card')
    pg.click('#groups .card:has(h3:text-is("Minuet in G"))'); pg.wait_for_selector('#score svg', timeout=20000); time.sleep(0.6)
    pg.click('#zoomIn'); pg.click('#zoomIn'); time.sleep(0.5)
    h0 = pg.evaluate("document.getElementById('scoreWrap').clientHeight")
    if not os.environ.get('SKIP_KEYS'):
        check('keyboard shown by default', pg.is_visible('#keys') and pg.is_checked('#keysOn'))
        pg.uncheck('#keysOn'); time.sleep(0.2)
        h1 = pg.evaluate("document.getElementById('scoreWrap').clientHeight")
        check('hiding the keyboard gives the music more room', not pg.is_visible('#keys') and h1 > h0 + 60, (h0, h1))
        check('note-names option hides with the keyboard', not pg.is_visible('#names'))
        pg.screenshot(path=shots + '/keys_hidden.png')
        pg.reload(); pg.wait_for_selector('#groups .card')
        pg.click('#groups .card:has(h3:text-is("Minuet in G"))'); pg.wait_for_selector('#score svg', timeout=20000); time.sleep(0.6)
        check('choice is remembered after a reload', not pg.is_visible('#keys') and not pg.is_checked('#keysOn'))
        pg.check('#keysOn'); time.sleep(0.2)
        check('keyboard comes back', pg.is_visible('#keys') and pg.is_visible('#names'))
    pg.click('#zoomIn'); pg.click('#zoomIn'); time.sleep(0.5)
    pg.click('#go')
    seen, t0 = [], time.time()
    while time.time() - t0 < secs:
        time.sleep(0.5); seen.append(pg.evaluate(POS))
        if not pg.evaluate("document.getElementById('report').hidden"): break
    scrolls = sorted(set(s['scroll'] for s in seen))
    print('scroll positions seen:', scrolls, '| view height', seen[0]['view'])
    check('the music scrolled while playing', len(scrolls) >= 2 and scrolls[-1] > 50, scrolls)
    settled = [s for i, s in enumerate(seen) if i > 1 and s['scroll'] == seen[i-1]['scroll'] and s['cur'] == seen[i-1]['cur'] and s['listening']]
    off = [s for s in settled if not (s['top'] >= 0 and (abs(s['top'] - 36) <= 14 or s['room'] <= 1))]
    check('the line being played sits at the top of the view (or the page is at its end)', not off, off[:3])
    check('the cursor was never out of view once settled', all(s['top'] >= 0 and s['top'] < s['view'] for s in settled), [s for s in settled if s['top'] < 0 or s['top'] >= s['view']][:3])
    st = pg.evaluate("({pct: document.getElementById('repPct').innerText, sub: document.getElementById('repSub').innerText})")
    print('run:', pg.evaluate('PianoCoach.audio && PianoCoach.audio.kind'), json.dumps(st), json.dumps(pg.evaluate('PianoCoach.mistakes.map(function(m){return [m.step,m.bar,m.played,m.expected]})')), pg.evaluate('PianoCoach.log.filter(function(l){return /done|wrong/.test(l)}).join(" | ")'))
    check('run still scores 100%', st['pct'] == '100%', st)
    pg.screenshot(path=shots + '/scrolled.png')
    check('no page errors', not logs, logs)
    b.close()
print('RESULT', 'ok' if not fails else 'FAILED: ' + ', '.join(fails)); sys.exit(1 if fails else 0)
