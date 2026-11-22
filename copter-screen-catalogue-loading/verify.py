"""Check two catalogue rows against wired handlers and previously recorded stock GUI runs."""
import csv
from pathlib import Path
import re
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "mission-planner-1.3.83-source"


def check_handler(row, button, handler, call):
    page = SOURCE / row["source"]
    designer = page.with_suffix(".Designer.cs").read_text(encoding="utf-8-sig")
    assert f"this.{button}.Click += new System.EventHandler(this.{handler});" in designer
    text = page.read_text(encoding="utf-8-sig")
    # Restrict the check to this handler; other calls from the same file share the catalogue row.
    body = re.search(r"(?ms)^        private void " + handler + r"\b.*?^        }", text)
    assert body and call in body.group()
    method = call.split("(")[0].split(".")[-1]
    assert method in row["mavlink_calls"].split(";")


def captured(study):
    return runpy.run_path(str(ROOT / study / "verify.py"))["verify"]()


def verify():
    subprocess.run([sys.executable, "-B", ROOT / "research-tools/build-page-catalogue.py", "--check"], check=True)
    with (ROOT / "coverage/page-catalogue.csv").open(encoding="utf8", newline="") as csvfile:
        rows = {row["page"]: row for row in csv.DictReader(csvfile)}
    loading = rows["ConfigParamLoading"]
    assert loading["mavlink_calls"] == "getParamList"
    check_handler(loading, "but_forceparams", "but_forceparams_Click", "MainV2.comPort.getParamList();")
    check_handler(rows["ConfigRawParams"], "BUT_writePIDS", "BUT_writePIDS_Click",
                  "MainV2.comPort.setParam(value, (double)_changes[value]);")

    baseline = captured("gui-original-copter-param-loading")
    retry = captured("gui-original-copter-param-retry")
    assert baseline["visible_parameters_received"] == retry["before_retry"] == 12
    assert baseline["retry_control_visible"] and not baseline["retry_clicked"]
    assert retry["background_list_requests_before_click"] == 3 and retry["foreground_list_requests_before_release"] == 1
    assert retry["after_retry"] == retry["reported_parameters"] == 1431 and retry["set_up_reloaded"]
    raw = captured("gui-original-copter-led-readback")
    assert raw["param_set_values"] == raw["echo_values"] == [2,3]
    return {"catalogue_pages": len(rows), "loading_retry_call": "getParamList", "complete_count": retry["after_retry"],
            "raw_params_confirmed_set_values": raw["param_set_values"]}


if __name__ == "__main__":
    print(verify())
