"""Launch a stock post-startup manual TCP display observation in an isolated Linux guest."""
import gzip
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = Path("/tmp/mission-planner-original-gui-nov21")
BASE = ROOT / "gui-original-copter-adsb-thread-samples/long-window/capture.sh"
CONTROL = ROOT / "gui-original-copter-adsb-early-stacks/positive-control/KnownReader.cs"


def prepare(confirmed=False):
    baseline = BASE.read_text()
    start = baseline.split('if [[ "${SKIP_STARTUP_PLUGINS:-0}" == 1 ]]; then\n    sleep 38')[0]
    start = start.replace(next(line for line in start.splitlines() if "<AutoConnect>" in line),
                          """            printf '<AutoConnect>[]</AutoConnect><comport>TCP</comport>\\n'""")
    start = start.replace("mono --interp --debug --trace=", "mcs -r:Mono.Debugger.Soft -out:/tmp/Reader.exe /evidence/Reader.cs\nmono --interp --debug --debugger-agent=transport=dt_socket,address=127.0.0.1:55873,server=y,suspend=y --trace=")
    start = start.replace("app_pid=$!\n", "app_pid=$!\nmono /tmp/Reader.exe >/evidence/client.tsv 2>&1 &\nreader_pid=$!\n")
    assert baseline.count("app_pid=$!\n") == 1 and "<AutoConnect>[]</AutoConnect>" in start
    start += (HERE / ("actions-confirmed.sh" if confirmed else "actions.sh")).read_text()
    reader = CONTROL.read_text()
    prefix = reader.split("        var limit = ")[0]
    body = reader.split("        var found = new List<string>();\n")[1].split('        Mark("detach begin");')[0]
    body = body.replace('            found.Add(name);\n', '')
    body = body.replace('Mark("sample-ready");', 'Mark("sample-ready " + phase);')
    reader = prefix + """
        foreach (var phase in new[] {"mandatory", "adsb-15", "adsb-45", "adsb-90"}) {
            while (!File.Exists("/evidence/request-" + phase)) {
                if (File.Exists("/evidence/stop-reader")) {
                    Mark("stop before " + phase);
                    vm.Detach();
                    Mark("detach returned");
                    return 0;
                }
                Thread.Sleep(50);
            }
""" + body + """
            Mark("complete " + phase + " frames " + frames.Count);
            File.WriteAllText("/evidence/done-" + phase, NowForFile());
        }
        Mark("detach begin");
        vm.Detach();
        Mark("detach returned");
        return 0;
    }

    static string NowForFile() { return DateTime.UtcNow.ToString("o"); }
}
"""
    return start, reader


def run(confirmed=False):
    destination = HERE / 'target-confirmed' if confirmed else HERE
    destination.mkdir(exist_ok=True)
    capture, reader = prepare(confirmed)
    prefix = ROOT / "research-tools/observe-original-copter-sensors.sh"
    command = prefix.read_text()
    marker = 'cp "$evidence/capture.sh" "$out/capture.sh"'
    assert command.count(marker) == 1
    with tempfile.TemporaryDirectory(prefix="adsb-manual-", dir=WORK) as temporary:
        stage = Path(temporary)
        (stage / "capture.sh").write_text(capture)
        (stage / "Reader.cs").write_text(reader)
        statements = [f'cp {shlex.quote(str(stage/name))} "$out/{name}"' for name in ("capture.sh", "Reader.cs")]
        statements.append('printf "%s" "$out" > ' + shlex.quote(str(stage / "path")))
        job = subprocess.run(["bash", "-c", command.replace(marker, "\n".join(statements)), str(prefix), "--copter"])
        guest = Path((stage / "path").read_text())
        for pattern in ("capture.sh","Reader.cs","observation.log","release.log","copter.log","client.tsv",
                        "initial-user-config.xml","windows-*.txt","request-*","done-*","outcome.txt"):
            for entry in guest.glob(pattern):
                shutil.copyfile(entry, destination / entry.name)
        for entry in guest.glob("screen-*.xwd"):
            if entry.stat().st_size:
                subprocess.run(["convert", entry, destination / (entry.stem + ".png")], check=True)
        for entry in (guest / "telemetry").glob("*.tlog"):
            with entry.open("rb") as src, gzip.open(destination / "vehicle.tlog.gz","wb") as dest:
                shutil.copyfileobj(src,dest)
        extracted = Path((guest / "extracted-path.txt").read_text().strip())
        subprocess.run([sys.executable, ROOT / "gui-original-mono-evidence-20261122/runtime/compare_archive.py",
                        ROOT / "mission-planner-portable.zip",extracted,destination / "archive-comparison.json"],check=True)
        (destination / "guest-status.json").write_text(json.dumps({"exit":job.returncode}) + "\n")
    return job.returncode


if __name__ == "__main__":
    sys.exit(run("--confirmed" in sys.argv[1:]))
