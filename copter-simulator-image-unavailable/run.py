"""Capture the released Multirotor selector with its local simulator image absent."""
from pathlib import Path
import argparse
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / 'gui-original-mono-evidence-20261122'
WORK = Path('/tmp/mission-planner-original-gui-nov21')


def capture(out):
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'release.log').exists():
        raise FileExistsError(out)
    guest = Path(tempfile.mkdtemp(dir=WORK / 'results', prefix='multirotor-image-'))
    app = Path(tempfile.mkdtemp(dir=WORK, prefix='mp-image-'))
    print(guest, flush=True)
    archive = ROOT / 'mission-planner-portable.zip'
    subprocess.run(['unzip', '-qo', archive, '-d', app], check=True)
    startup = (BASE / 'disconnected/capture.sh').read_text().split('# An operator reads')[0]
    for old, new in [
        ('Xvfb "$DISPLAY" -screen', 'mkdir -p /tmp/framebuffer\nXvfb "$DISPLAY" -fbdir /tmp/framebuffer -screen'),
        ('xwd -silent -root -out', 'cp /tmp/framebuffer/Xvfb_screen0'),
        ('<Config><DisabledPlugins>', '<Config><AutoConnect>[]</AutoConnect><sitl_download_version>3</sitl_download_version><DisabledPlugins>'),
        ('i<100;i++', 'i<180;i++'),
    ]:
        assert startup.count(old) == 1
        startup = startup.replace(old, new)
    (guest / 'capture.sh').write_text(startup + (HERE / 'actions.sh').read_text())
    image = WORK / 'root'
    args = [image / 'usr/bin/bwrap', '--die-with-parent', '--new-session', '--unshare-all',
            '--cap-drop', 'ALL', '--clearenv', '--ro-bind', image, '/', '--proc', '/proc', '--dev', '/dev',
            '--tmpfs', '/tmp', '--tmpfs', '/home/test', '--tmpfs', '/var/lib/xkb',
            '--bind', app, '/opt/mp', '--bind', guest, '/evidence', '--chdir', '/opt/mp']
    env = dict(HOME='/home/test', USER='test', LANG='C.UTF-8', PATH='/usr/bin:/bin',
               XDG_CONFIG_HOME='/home/test/.config', XDG_DATA_HOME='/home/test/.local/share',
               DISPLAY=':59', SKIP_STARTUP_PLUGINS='2', LIBGL_ALWAYS_SOFTWARE='1')
    for key,value in env.items():
        args.extend(['--setenv', key, value])
    result = subprocess.run([*args, '/bin/bash', '/evidence/capture.sh'])
    for pat in ('*.log','*.txt','*.xml','capture.sh'):
        for f in guest.glob(pat):
            shutil.copyfile(f,out/f.name)
    for frame in guest.glob('screen-*.xwd'):
        if frame.stat().st_size:
            subprocess.run(['convert', frame, out / (frame.stem + '.png')], check=True)
    subprocess.run([sys.executable, BASE / 'runtime/compare_archive.py', archive, app,
                    out / 'archive-comparison.json'], check=True)
    result.check_returncode()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    capture(parser.parse_args().out)
