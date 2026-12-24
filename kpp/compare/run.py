# Runs an area's script with a Blender until it is through: run.py PROGRAM AREA[:PART] OUT [NAME-PART...]. A case that
# ends the program is written as CRASH and passed over by the next run. OPTIONS in the environment are Blender's own.
import os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
program, area, out, only = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
# (AREA:PART: the cases whose name has PART, _ for a space, so that several parts run side by side)
area, _, part = area.partition(':')
only = ([part.replace('_', ' ')] if part else []) + only
home = out + '.home'
os.makedirs(home, exist_ok=True)
environment = dict(os.environ, HOME=home, XDG_CACHE_HOME=home + '/.cache', TMPDIR=home, BLENDER_USER_RESOURCES=home,
    PYTHONDONTWRITEBYTECODE='1')
if os.path.exists(out):
    os.rename(out, out + '.before')
crashes = 0
while True:
    command = [program, '-b', '--factory-startup'] + os.environ.get('OPTIONS', '').split() + ['--python-exit-code', '7',
        '--python', os.path.join(here, area + '.py'), '--', out] + only
    try:
        r = subprocess.run(command, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=float(os.environ.get('LIMIT', '300')))
        code, text = r.returncode, r.stdout.decode(errors='replace')
    except subprocess.TimeoutExpired as e:
        code, text = 'time', (e.stdout or b'').decode(errors='replace')
    with open(out + '.log', 'a') as f:
        f.write(text)
    if 'WIDE DONE' in text:
        break
    now = open(out + '.now').read() if os.path.exists(out + '.now') else ''
    if not now or crashes > 400:
        print('no case to pass over, exit', code, text[-1500:])
        break
    crashes += 1
    with open(out, 'a') as f:
        f.write('%s\tCRASH %s\n' % (now, code))
    os.remove(out + '.now')
print(area, 'crashes', crashes)
