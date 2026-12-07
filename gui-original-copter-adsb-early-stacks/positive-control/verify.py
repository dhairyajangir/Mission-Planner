"""Check the retained soft-debugger calls and known WinForms stack in order."""
from datetime import datetime
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent


def verify():
    text = (HERE / "client.tsv").read_text().splitlines()
    events = [line.split("\t", 1)[1] for line in text]
    times = [datetime.fromisoformat(line.split("\t")[0][:-2] + "+00:00") for line in text]
    assert times == sorted(times)
    required = ["connect returned", "event VMStart", "vmstart resume returned", "sample-ready",
                "suspend begin", "suspend returned", "getthreads begin", "thread name Base Thread",
                "getframes begin", "resume begin", "resume returned", "detach begin", "detach returned"]
    indices = [events.index(label) for label in required]
    assert indices == sorted(indices)
    count, = [int(event.split()[-1]) for event in events if event.startswith("getframes returned ")]
    frames = [event.split("\t") for event in events if event.startswith("frame\t")]
    assert len(frames) == count and all(len(frame) == 3 for frame in frames)
    names = [frame[2] for frame in frames]
    ordered = ["KnownUI::SpinOnUI", "KnownUI::MiddleFrame", "KnownUI::EnterKnownChain",
               "System.Windows.Forms.Application::RunLoop", "System.Windows.Forms.Application::Run", "KnownUI::Main"]
    assert [names.index(name) for name in ordered] == sorted(names.index(name) for name in ordered)
    assert all(int(frame[1]) >= 0 for frame in frames if frame[2] in ordered)
    assert (HERE / "status.txt").read_text().splitlines() == ["reader=0", "target=0"]
    assert "target exited" in (HERE / "target.log").read_text()
    assert re.findall(r"^\s*(\w+):\s+\d+", (HERE / "interfaces.txt").read_text(), re.M) == ["lo"]
    assert "6.8.0.105+dfsg-3.6ubuntu2" in (HERE / "runtime.txt").read_text()
    assert (HERE / "member-hashes.txt").read_text().splitlines() == [
        "694bbbe53b678d374cff2d41c5ce6dd06987314e5127606ac3052c85ca1cb041  /usr/bin/mono-sgen",
        "808bcc4acb4e6362597a785be0fe6d0a6596fc40e6b342323ff306336d4a5a75  /usr/lib/mono/4.5/Mono.Debugger.Soft.dll"]
    print(f"Verified {count} frames, ordered managed call chain, VM resume/detach and two clean exits.")


if __name__ == "__main__":
    verify()
