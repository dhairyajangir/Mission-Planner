"""Observe the stock WinForms process in the existing private, loopback-only fixture."""
from pathlib import Path
import gzip
import shlex
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = Path("/tmp/mission-planner-original-gui-nov21")


def run():
    baseline = ROOT / "gui-original-copter-adsb-thread-samples/capture.sh"
    original = baseline.read_text()
    prefix, actions = original.split("sample_main() {", 1)
    prefix = prefix.replace("mono --interp --debug --trace=", "mono --interp --debug --debugger-agent=transport=dt_socket,address=127.0.0.1:55873,server=y,suspend=n --trace=")
    actions = "wait_log() {" + actions.split("wait_log() {", 1)[1]
    actions = actions.split('echo "$(date -u +%FT%TZ) begin Mandatory samples"')[0]
    actions += '''
mcs -r:Mono.Debugger.Soft -out:/tmp/StackReader.exe /evidence/StackReader.cs || { retain_log; exit 1; }
mono /tmp/StackReader.exe > /evidence/managed-stacks.tsv 2>&1 &
client_pid=$!
sample_stage() {
    local stage="$1"
    date -u +%FT%T.%NZ > "/evidence/request-$stage"
    for ((i=0;i<150;i++)); do
        [[ -f "/evidence/done-$stage" ]] && return 0
        kill -0 "$client_pid" || return 1
        sleep 0.1
    done
    return 1
}
sample_stage mandatory || { retain_log; exit 1; }
echo "$(date -u +%FT%T.%NZ) click ADSB"
xdotool mousemove 154 552 click 1
wait_log 'ConfigADSB ADSB'
xdotool mousemove 1230 750
sleep 3
capture_adsb adsb
sample_stage adsb || { retain_log; exit 1; }
wait "$client_pid"
capture_adsb late
retain_log
'''
    launcher = ROOT / "research-tools/observe-original-copter-sensors.sh"
    script = launcher.read_text()
    marker = 'cp "$evidence/capture.sh" "$out/capture.sh"'
    assert script.count(marker) == 1
    with tempfile.TemporaryDirectory(dir=WORK, prefix="managed-stacks-") as temp:
        temp = Path(temp)
        (temp / "capture.sh").write_text(prefix + actions)
        collect = 'cp ' + shlex.quote(str(temp / "capture.sh")) + ' "$out/capture.sh"\n'
        collect += 'cp ' + shlex.quote(str(HERE / "StackReader.cs")) + ' "$out/StackReader.cs"\n'
        collect += 'printf "%s" "$out" > ' + shlex.quote(str(temp / "result"))
        proc = subprocess.run(["bash", "-c", script.replace(marker, collect), str(launcher), "--copter"])
        guest = Path((temp / "result").read_text())
    for name in ("capture.sh", "managed-stacks.tsv", "release.log", "copter.log", "observation.log", "initial-user-config.xml",
                 "windows-startup.txt",
                 "thread-identity.txt", "windows-mandatory.txt", "windows-adsb.txt", "windows-late.txt"):
        if (guest / name).exists():
            shutil.copyfile(guest / name, HERE / name)
    for tag in ("mandatory", "adsb", "late"):
        for prefix in ("root", "screen"):
            picture = guest / f"{prefix}-{tag}.xwd"
            if picture.is_file() and picture.stat().st_size:
                subprocess.run(["convert", picture, HERE / (picture.stem + ".png")], check=True)
    if proc.returncode and (guest / "screen-startup.xwd").exists():
        subprocess.run(["convert", guest / "screen-startup.xwd", HERE / "screen-startup.png"], check=True)
    app = Path((guest / "extracted-path.txt").read_text().strip())
    subprocess.run([sys.executable, ROOT / "gui-original-mono-evidence-20261122/runtime/compare_archive.py",
                    ROOT / "mission-planner-portable.zip", app, HERE / "archive-comparison.json"], check=True)
    for log in (guest / "telemetry").glob("*.tlog"):
        with log.open("rb") as src, gzip.open(HERE / "vehicle.tlog.gz", "wb") as dest:
            shutil.copyfileobj(src, dest)
    proc.check_returncode()


if __name__ == "__main__":
    run()
