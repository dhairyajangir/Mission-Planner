"""Run the stock ADS-B page with an early debugger handshake in the private guest."""
import argparse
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
BASE = ROOT / "gui-original-copter-adsb-thread-samples/long-window"
OLD_READER = ROOT / "gui-original-copter-adsb-managed-stacks/StackReader.cs"


def prepare(startup_samples=False):
    script = (BASE / "capture.sh").read_text()
    command = "mono --interp --debug --trace="
    assert script.count(command) == 1
    script = script.replace(command,
        'mcs -r:Mono.Debugger.Soft -out:/tmp/Reader.exe /evidence/Reader.cs\n'
        'mono --interp --debug --debugger-agent=transport=dt_socket,address=127.0.0.1:55873,server=y,suspend=y --trace=')
    marker = 'app_pid=$!\n'
    assert script.count(marker) == 1
    script = script.replace(marker, marker + 'timeout 480 mono /tmp/Reader.exe > /evidence/stacks.tsv 2>&1 &\nreader_pid=$!\n')
    marker = 'echo "$(date -u +%FT%TZ) begin Mandatory samples"'
    assert script.count(marker) == 1
    script = script.replace(marker, 'touch /evidence/request-mandatory\n' + marker)
    marker = '    snapshot "adsb-$delay"'
    assert script.count(marker) == 1
    script = script.replace(marker, '    touch "/evidence/request-adsb-$delay"\n' + marker)
    script += '\nwait "$reader_pid"\n'
    reader = OLD_READER.read_text()
    old = 'var vm = VirtualMachineManager.Connect(new IPEndPoint(IPAddress.Loopback, 55873));'
    assert reader.count(old) == 1
    reader = reader.replace(old, '''VirtualMachine vm = null;
        for (int attempt = 0; attempt < 50; ++attempt) {
            try {
                vm = VirtualMachineManager.Connect(new IPEndPoint(IPAddress.Loopback, 55873));
                break;
            } catch (System.Net.Sockets.SocketException) { Thread.Sleep(200); }
        }
        if (vm == null) return 3;
        var startup = vm.GetNextEventSet();
        Console.WriteLine("startup\\t" + startup.Events[0].EventType + "\\t" + Now());
        Console.Out.Flush();
        vm.Resume();''').replace('{ "mandatory", "adsb" }','{ "mandatory", "adsb-15", "adsb-45", "adsb-90" }').replace('AddSeconds(120)','AddSeconds(400)')
    if startup_samples:
        reader = reader.replace('{ "mandatory",', '{ "startup-early", "startup-later", "mandatory",')
        marker = 'sleep 6\nsnapshot startup'
        assert script.count(marker) == 1
        # Include a startup-only observation even if the application never opens SETUP.
        watch = r'''(
    for ((n=0;n<120;n++)); do
        if grep -Fq 'start AutoConnect' /evidence/release.log; then break; fi
        sleep 1
    done
    grep -Fq 'start AutoConnect' /evidence/release.log || exit 1
    for phase in startup-early startup-later; do
        sleep 12
        date -u +%FT%T.%NZ > "/evidence/request-$phase"
        xwininfo -root -tree > "/evidence/windows-$phase.txt" || true
        cp /tmp/framebuffer/Xvfb_screen0 "/evidence/screen-$phase.xwd"
        echo "$(date -u +%FT%T.%NZ) requested $phase"
    done
) &
'''
        marker = 'if [[ "${SKIP_STARTUP_PLUGINS:-0}" == 1 ]]; then\n    sleep 38'
        assert script.count(marker) == 1
        script = script.replace(marker, watch + marker)
        script = script.replace('i<220;i++', 'i<120;i++')
    return script, reader


def run(startup_samples=False):
    out = HERE / "startup-sampling" if startup_samples else HERE
    out.mkdir(exist_ok=True)
    script, reader = prepare(startup_samples)
    launcher = ROOT / "research-tools/observe-original-copter-sensors.sh"
    template = launcher.read_text()
    line = 'cp "$evidence/capture.sh" "$out/capture.sh"'
    assert template.count(line) == 1
    with tempfile.TemporaryDirectory(prefix="adsb-early-", dir=WORK) as tmp:
        stage = Path(tmp)
        (stage / "capture.sh").write_text(script)
        (stage / "Reader.cs").write_text(reader)
        copies = [f'cp {shlex.quote(str(stage/name))} "$out/{name}"' for name in ("capture.sh", "Reader.cs")]
        copies.append('printf "%s" "$out" > ' + shlex.quote(str(stage / "path")))
        job = subprocess.run(["bash", "-c", template.replace(line, "\n".join(copies)), str(launcher), "--copter"])
        guest = Path((stage / "path").read_text())
    for pattern in ("capture.sh", "Reader.cs", "release.log", "copter.log", "initial-user-config.xml",
                    "observation.log", "stacks.tsv", "windows-*.txt", "samples-*.tsv", "thread-identity.txt"):
        for entry in guest.glob(pattern):
            shutil.copyfile(entry, out / entry.name)
    for entry in guest.glob("screen-*.xwd"):
        if entry.stat().st_size:
            subprocess.run(["convert", entry, out / (entry.stem + ".png")], check=True)
    for entry in (guest / "telemetry").glob("*.tlog"):
        with entry.open("rb") as source, gzip.open(out / "vehicle.tlog.gz", "wb") as dest:
            shutil.copyfileobj(source, dest)
    app = Path((guest / "extracted-path.txt").read_text().strip())
    subprocess.run([sys.executable, ROOT / "gui-original-mono-evidence-20261122/runtime/compare_archive.py",
                    ROOT / "mission-planner-portable.zip", app, out / "archive-comparison.json"], check=True)
    job.check_returncode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--startup-samples", action="store_true")
    run(parser.parse_args().startup_samples)
