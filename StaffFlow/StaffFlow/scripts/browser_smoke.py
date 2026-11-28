"""End-to-end regression checks with fresh demo data and a real Chromium browser."""
import argparse
import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Thread
import time
import sys
from urllib.request import urlopen

import uvicorn
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from staffflow.app import create_app


def run(output: Path | None):
    with TemporaryDirectory() as temp, socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        base = f"http://127.0.0.1:{listener.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(create_app(Path(temp)/"test.db", demo=True), log_level="error"))
        thread = Thread(target=server.run, kwargs={"sockets":[listener]}, daemon=True)
        thread.start()
        try:
            for attempt in range(50):
                if server.started:
                    break
                time.sleep(0.1)
            with urlopen(base,timeout=3) as response:
                assert response.status == 200
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
                desktop = browser.new_page(viewport={"width":1366,"height":768})
                failures = []
                desktop.on("pageerror", lambda error: failures.append(str(error)))
                desktop.goto(base)
                if output:
                    output.mkdir(parents=True,exist_ok=True)
                    desktop.get_by_role("button",name="Alex Morgan Manager").wait_for()
                    desktop.screenshot(path=str(output/"login.png"))
                desktop.get_by_role("button",name="Alex Morgan Manager").click()
                expect(desktop.get_by_role("heading",name="Team overview")).to_be_visible()
                desktop.get_by_role("button",name="Tasks",exact=True).click()
                desktop.get_by_label("Task name").fill("Check Friday handover")
                desktop.get_by_label("Assign to").select_option(label="Maya Lewis")
                desktop.get_by_label("Due date").fill("2026-12-01")
                desktop.get_by_role("button",name="Assign task",exact=True).click()
                expect(desktop.get_by_text("Task assigned.")).to_be_visible()
                desktop.get_by_role("button",name="Team updates",exact=True).click()
                desktop.get_by_label("Title",exact=True).fill("Monday shift")
                desktop.get_by_label("Message",exact=True).fill("Collect your handover before starting.")
                desktop.get_by_role("button",name="Post update").click()
                expect(desktop.get_by_text("Team update posted.")).to_be_visible()
                desktop.get_by_role("button",name="Overview",exact=True).click()
                expect(desktop.get_by_text("Monday shift")).to_be_visible()
                if output: desktop.screenshot(path=str(output/"overview.png"))
                desktop.get_by_role("button",name="Sign out").click()
                phone = browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
                phone.on("pageerror", lambda error: failures.append(str(error)))
                phone.goto(base)
                phone.get_by_role("button",name="Maya Lewis Employee").click()
                expect(phone.get_by_text("Monday shift")).to_be_visible()
                phone.get_by_role("button",name="Complete Check Friday handover").click()
                expect(phone.get_by_text("Task completed.")).to_be_visible()
                phone.get_by_role("button",name="Feedback",exact=True).click()
                phone.get_by_label("Your message").fill("The handover is complete.")
                phone.get_by_role("button",name="Send feedback",exact=True).click()
                expect(phone.get_by_text("Feedback sent.")).to_be_visible()
                expect(phone.get_by_role("navigation").get_by_text("Payroll")).to_have_count(0)
                phone.get_by_role("button",name="Sign out").click()
                phone.get_by_role("button",name="Sam Cole Payroll").click()
                phone.get_by_role("button",name="Payroll",exact=True).click()
                phone.get_by_role("button",name="Try swapped deductions").click()
                expect(phone.get_by_role("cell",name="Amount mismatch")).to_have_count(2)
                phone.get_by_role("button",name="Try corrected payroll").click()
                expect(phone.get_by_role("cell",name="Matched",exact=True)).to_have_count(2)
                phone.get_by_label("Expected deductions").set_input_files(str(ROOT/"examples/expected.csv"))
                phone.get_by_label("Payroll export").set_input_files(str(ROOT/"examples/payroll.csv"))
                phone.get_by_role("button",name="Compare files",exact=True).click()
                expect(phone.get_by_role("cell",name="Amount mismatch")).to_have_count(2)
                assert phone.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Mobile page overflow"
                if output: phone.screenshot(path=str(output/"payroll-mobile.png"),full_page=True)
                desktop.get_by_role("button",name="Alex Morgan Manager").click()
                desktop.get_by_role("button",name="Feedback",exact=True).click()
                expect(desktop.get_by_text("The handover is complete.")).to_be_visible()
                assert not failures, failures
                browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots",type=Path)
    run(parser.parse_args().screenshots)
    print("Desktop and mobile workflows passed.")
