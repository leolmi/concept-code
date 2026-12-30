"""Le immagini: la home di Atlas con prodotti finti, nelle sei lingue, e Atlas per il sito e per il README.

    python -I site/shots.py [<lingua>...]      (se mancano: tutte, insieme; un altro browser: variabile BROWSER)

Scrive `site/assets/` e `docs/assets/atlas.png`. I prodotti veri e le impostazioni di chi lo lancia non c'entrano: tutto sta in una
cartella temporanea, con repository git fatti lì. Serve Chrome o Edge, e git. Si rilancia quando cambia l'aspetto di Atlas o della home.
"""
import datetime
import os
import shutil
import subprocess
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build  # noqa: E402
from conceptlib import home, settings  # noqa: E402
from conceptlib.lexicon import read_text, write_text  # noqa: E402

ASSETS = os.path.join(HERE, 'assets')
BROWSERS = [r'C:\Program Files\Google\Chrome\Application\chrome.exe', r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
            '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', 'google-chrome', 'chromium']

# Che cos'è ogni prodotto finto, le sue cose da fare e le note, nella lingua della schermata.
SAID = {
    'en': dict(library='Loans, due dates and fines of a neighborhood library.', greetings='The smallest program: it greets whoever writes their name.',
               clinic='Appointments and reminders for a small clinic.', invoices='Invoices and payments for the workshop.',
               recipes='The family recipes, with quantities per person.', site='The old website, kept as it was.',
               todo=['Ask the clinic about holidays', 'Reminder the day before'], notes=[('library', 'Ask the librarians if 5 loans are enough.'), ('clinic', 'Show the calendar to the front desk.')]),
    'it': dict(library='Prestiti, scadenze e multe di una biblioteca di quartiere.', greetings='Il programma più piccolo: saluta chi scrive il proprio nome.',
               clinic='Appuntamenti e promemoria di un piccolo ambulatorio.', invoices='Fatture e pagamenti dell’officina.',
               recipes='Le ricette di famiglia, con le dosi per persona.', site='Il vecchio sito, lasciato com’era.',
               todo=['Chiedere all’ambulatorio delle festività', 'Promemoria il giorno prima'], notes=[('library', 'Chiedere ai bibliotecari se 5 prestiti bastano.'), ('clinic', 'Far vedere il calendario alla segreteria.')]),
    'es': dict(library='Préstamos, vencimientos y multas de una biblioteca de barrio.', greetings='El programa más pequeño: saluda a quien escribe su nombre.',
               clinic='Citas y recordatorios de un pequeño consultorio.', invoices='Facturas y pagos del taller.',
               recipes='Las recetas de la familia, con cantidades por persona.', site='El sitio web antiguo, tal como estaba.',
               todo=['Preguntar al consultorio por los festivos', 'Recordatorio el día anterior'], notes=[('library', 'Preguntar a los bibliotecarios si bastan 5 préstamos.'), ('clinic', 'Enseñar el calendario a recepción.')]),
    'de': dict(library='Ausleihen, Fristen und Gebühren einer Stadtteilbibliothek.', greetings='Das kleinste Programm: Es grüßt alle, die ihren Namen schreiben.',
               clinic='Termine und Erinnerungen für eine kleine Praxis.', invoices='Rechnungen und Zahlungen der Werkstatt.',
               recipes='Die Familienrezepte, mit Mengen pro Person.', site='Die alte Website, unverändert aufbewahrt.',
               todo=['Die Praxis nach Feiertagen fragen', 'Erinnerung am Vortag'], notes=[('library', 'In der Bibliothek fragen, ob 5 Ausleihen reichen.'), ('clinic', 'Den Kalender am Empfang zeigen.')]),
    'zh': dict(library='社区图书馆的借阅、到期日和罚款，一处管理，随时可查，规则一致。', greetings='最小的程序：向写下名字的人打招呼，仅此而已，适合入门。',
               clinic='小型诊所的预约和提醒，供前台与医生共同使用，每天更新。', invoices='修理厂的发票和付款记录，按客户和月份整理，方便查询核对。',
               recipes='家里的菜谱，按人数计算用量，全家人都可以添加和修改。', site='旧网站，原样保留，不再更新，只供需要时查阅以前的内容。',
               todo=['向诊所确认节假日安排', '提前一天提醒'], notes=[('library', '问问图书管理员，5 本的上限够不够。'), ('clinic', '给前台看一下日历。')]),
    'ja': dict(library='地域の図書館の貸出、返却期限、延滞料をまとめて管理します。', greetings='いちばん小さなプログラム。名前を書いた人にあいさつします。',
               clinic='小さな診療所の予約とお知らせを受付と医師で共有します。', invoices='修理工場の請求書と支払いを顧客ごと、月ごとに整理します。',
               recipes='家族のレシピ集。人数に合わせて材料の分量を計算します。', site='以前のウェブサイト。当時のまま残してあり、更新はしません。',
               todo=['診療所に祝日を確認する', '前日に知らせる'], notes=[('library', '貸出は5冊で足りるか、司書に聞く。'), ('clinic', '受付にカレンダーを見せる。')]),
}


def git(folder, *args, days=0):
    when = (datetime.datetime.now().astimezone() - datetime.timedelta(days=days)).isoformat(timespec='seconds')
    who = dict(os.environ, GIT_AUTHOR_NAME='Demo', GIT_AUTHOR_EMAIL='demo@example.com', GIT_COMMITTER_NAME='Demo', GIT_COMMITTER_EMAIL='demo@example.com',
               GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
    subprocess.run(['git', '-C', folder, '-c', 'core.autocrlf=false', *args], check=True, env=who, stdout=subprocess.DEVNULL)


def product(root, name, about, days, remote=True, files=None, copy=None):
    folder = os.path.join(root, name)
    shutil.copytree(os.path.join(build.ROOT, 'examples', copy), folder, ignore=shutil.ignore_patterns('*.html')) if copy else os.makedirs(folder)
    for path, text in dict(files or {}, **({'README.md': '# %s\n\n%s\n' % (name, about)} if about else {})).items():
        os.makedirs(os.path.dirname(os.path.join(folder, path)), exist_ok=True)
        write_text(os.path.join(folder, path), text)
    git(folder, 'init', '-q', '-b', 'main')
    git(folder, 'add', '.')
    git(folder, 'commit', '-q', '-m', 'Version 1', days=days)
    if remote:  # un indirizzo d'esempio, che nessuno contatta: serve a dire «tutto inviato»
        git(folder, 'remote', 'add', 'origin', 'https://github.com/example/%s.git' % name)
        git(folder, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
    return folder


def products(root, code):
    said = SAID[code]
    library = product(root, 'library', said['library'], 1, copy=build.LIBRARY.get(code, 'library-en'))
    program = build.model.parse_project(library)['program']['name']
    product(root, 'library-cloud', '', 6, files={'.concept/release.md': '# Release: library-cloud\n\nProgetto: ../library\nProgramma: %s 1.1\n\n## Verifica\n\n- Esempi: 42 su 42 superati\n' % program})
    greetings = product(root, 'greetings', said['greetings'], 3, copy=build.HELLO.get(code, 'hello-' + code))
    clinic = product(root, 'clinic', said['clinic'], 0, files={'TODO.md': ''.join('- [ ] %s\n' % t for t in said['todo'])})
    for name in ('calendar.js', 'reminders.js', 'style.css'):
        write_text(os.path.join(clinic, name), '')
    invoices = product(root, 'invoices', said['invoices'], 9)
    product(root, 'recipes', said['recipes'], 21, remote=False)
    product(root, 'old-website', said['site'], 400)
    # un errore vero: lo stesso esempio scritto due volte
    path = os.path.join(greetings, 'greetings.concept.md')
    text = read_text(path)
    write_text(path, text + text[text.rindex('\n### '):])
    git(greetings, 'commit', '-q', '-am', 'Version 2', days=2)
    git(greetings, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
    for asked in ({'addFolder': root}, {'favorite': library}, {'favorite': invoices}, {'language': code}):
        settings.change(asked)
    where = {'library': library, 'clinic': clinic}
    for name, text in said['notes']:
        settings.add_note(text, where[name], name)


def browser():
    asked = [os.environ['BROWSER']] if os.environ.get('BROWSER') else BROWSERS
    found = next((b for b in asked if os.path.isfile(b) or shutil.which(b)), None)
    if not found:
        raise SystemExit('Serve Chrome o Edge: il percorso si dice nella variabile BROWSER')
    return found


def shoot(exe, url, out, width, height, profile, scale=2):
    if os.path.exists(out):
        os.remove(out)
    subprocess.run([exe, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run', '--user-data-dir=' + profile, '--force-device-scale-factor=%s' % scale,
                    '--window-size=%d,%d' % (width, height), '--force-prefers-reduced-motion', '--virtual-time-budget=6000', '--screenshot=' + out, url],
                   check=True, timeout=120, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not os.path.exists(out):
        raise SystemExit('Nessuna immagine: ' + out)
    print(os.path.relpath(out, build.ROOT), os.path.getsize(out) // 1024, 'KB')


def main(codes):
    exe = browser()
    os.makedirs(ASSETS, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        profile, as_url = os.path.join(tmp, 'browser'), lambda p: 'file:///' + p.replace(os.sep, '/').lstrip('/')
        for code in codes:
            os.environ['CONCEPT_CODE_HOME'] = os.path.join(tmp, 'settings-' + code)
            root = os.path.join(tmp, code)
            os.makedirs(root)
            products(root, code)
            server, url, stop = home.server(0)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            for theme in ('light', 'dark'):
                settings.change({'theme': theme})
                shoot(exe, url + '#library', os.path.join(ASSETS, 'home-%s-%s.webp' % (code, theme)), 1280, 640, profile)
            server.shutdown()
            stop()
            settings.change({'theme': 'light'})
            page, data = build.atlas(build.LIBRARY.get(code, 'library-en'), code)
            path = os.path.join(tmp, 'atlas-%s.html' % code)
            write_text(path, page)
            url = as_url(path) + '#' + build.views(data)['limit']
            shoot(exe, url, os.path.join(ASSETS, 'atlas-%s.webp' % code), 1000, 640, profile)
            if code == 'en':
                shoot(exe, url, os.path.join(build.ROOT, 'docs', 'assets', 'atlas.png'), 1400, 600, profile)


if __name__ == '__main__':
    asked = sys.argv[1:] or build.ORDER
    if len(asked) == 1:
        main(asked)
    else:  # una lingua per processo: impostazioni e lessico sono uno per volta
        jobs = [subprocess.Popen([sys.executable, '-I', os.path.abspath(__file__), c]) for c in asked]
        sys.exit(max(j.wait() for j in jobs))
