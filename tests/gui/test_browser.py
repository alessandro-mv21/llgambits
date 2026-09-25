"""Optional real-browser checks: uv run --with playwright python -m pytest tests/gui/test_browser.py."""

import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")
expect = playwright_api.expect
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def server_url():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryFile(mode="w+") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "src.gui.app", "--no-browser", "--port", str(port)],
            cwd=ROOT,
            # Run the app normally, not through NiceGUI's own pytest plugin.
            env={
                key: value
                for key, value in os.environ.items()
                if key != "PYTEST_CURRENT_TEST"
            },
            stdout=log,
            stderr=log,
        )
        try:
            for _ in range(100):
                try:
                    with urlopen(url, timeout=1) as response:
                        if response.status == 200:
                            break
                except URLError, TimeoutError:
                    if process.poll() is not None:
                        log.seek(0)
                        pytest.fail(log.read())
                    time.sleep(0.1)
            else:
                pytest.fail("NiceGUI did not start")
            yield url
        finally:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        log.seek(0)
        output = log.read()
        assert "Traceback (most recent call last)" not in output, output


@pytest.fixture
def page(server_url):
    with playwright_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport={"width": 1440, "height": 1100})
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(server_url)
        expect(page.get_by_test_id("current-unit")).to_have_text("paperina")
        yield page
        browser.close()
        assert not errors


def test_inspection_move_and_end_turn(page):
    page.get_by_role("button", name="Inspect pippo", exact=True).click()
    expect(page.get_by_test_id("selected-unit")).to_have_text("pippo")
    expect(page.get_by_test_id("current-unit")).to_have_text("paperina")
    page.get_by_role("button", name=re.compile("^Move")).click()
    expect(page.get_by_test_id("cell-2-0")).to_have_class(re.compile("reachable"))
    page.get_by_test_id("cell-2-0").click()
    expect(page.get_by_test_id("cell-2-0")).to_contain_text("paperina")
    expect(page.get_by_role("button", name=re.compile("^Move"))).to_be_disabled()
    expect(page.get_by_text("paperina: (2, 1) → (2, 0).", exact=True)).to_be_visible()
    page.get_by_role("button", name="End turn →", exact=True).click()
    expect(page.get_by_test_id("current-unit")).to_have_text("paperino")


def test_complete_battle_ko_and_reset(page):
    for target, next_actor in [
        ("cell-1-1", "paperino"),
        ("cell-1-2", "pippo"),
        ("cell-2-1", "pluto"),
        ("cell-2-2", "paperina"),
    ]:
        page.get_by_role("button", name=re.compile("^Attack")).click()
        expect(page.get_by_test_id(target)).to_have_class(re.compile("targetable"))
        page.get_by_test_id(target).click()
        expect(page.get_by_role("button", name=re.compile("^Attack"))).to_be_disabled()
        page.get_by_role("button", name="End turn →", exact=True).click()
        expect(page.get_by_test_id("current-unit")).to_have_text(next_actor)
    page.get_by_role("button", name=re.compile("^Attack")).click()
    page.get_by_test_id("cell-1-1").click()
    expect(page.get_by_test_id("cell-1-1")).to_contain_text("KO")
    expect(page.locator(".victory")).to_have_count(0)
    page.get_by_role("button", name=re.compile("^Move")).click()
    expect(page.get_by_test_id("cell-1-1")).not_to_have_class(re.compile("reachable"))
    page.get_by_role("button", name="End turn →", exact=True).click()
    expect(page.get_by_test_id("current-unit")).to_have_text("paperino")
    page.get_by_role("button", name=re.compile("^Attack")).click()
    page.get_by_test_id("cell-1-2").click()
    expect(page.locator(".victory")).to_contain_text("Battle over")
    expect(page.get_by_role("button", name="End turn →", exact=True)).to_be_disabled()
    page.get_by_role("button", name="Inspect pippo", exact=True).click()
    expect(page.locator(".inspector")).to_contain_text("KO · OBSTACLE")
    page.get_by_role("button", name="Restart scenario", exact=True).click()
    page.get_by_role("button", name="Confirm restart", exact=True).click()
    expect(
        page.get_by_text("Waiting for the first command.", exact=True)
    ).to_be_visible()
    expect(page.get_by_test_id("current-unit")).to_have_text("paperina")
    expect(page.get_by_test_id("cell-1-1")).to_contain_text("4/4 HP")


def test_skill_mode_targets_and_uses_a_skill(page):
    page.get_by_role("button", name=re.compile("^Fireball")).click()
    expect(page.get_by_test_id("cell-1-1")).to_have_class(re.compile("targetable"))
    expect(page.get_by_test_id("cell-2-2")).not_to_have_class(re.compile("targetable"))
    page.get_by_test_id("cell-1-1").click()
    expect(page.get_by_test_id("cell-1-1")).to_contain_text("KO")
    expect(
        page.get_by_text("paperina deals 4 damage to pippo. HP left: 0.")
    ).to_be_visible()
    expect(page.get_by_role("button", name=re.compile("^Heal"))).to_be_disabled()


@pytest.fixture
def user_files():
    # The server saves in the real user/ directory: remove the test's files around it
    paths = {
        "skill": ROOT / "user" / "skills" / "browser_spark.json",
        "scenario": ROOT / "user" / "scenarios" / "two_vs_two_copy.json",
    }
    for path in paths.values():
        path.unlink(missing_ok=True)
    yield paths
    for path in paths.values():
        path.unlink(missing_ok=True)


def test_new_skill_is_given_to_a_unit_and_used(page, user_files):
    # The Skills tab opens on the form of a new skill
    page.get_by_role("tab", name="Skills").click()
    page.get_by_label("ID (file name)").fill("browser_spark")
    page.get_by_label("Name", exact=True).fill("Scintilla")
    page.get_by_role("button", name="Save to user/skills").click()
    expect(page.get_by_text("Saved to user/skills/browser_spark.json")).to_be_visible()
    assert user_files["skill"].is_file()

    page.get_by_role("tab", name="Scenarios").click()
    page.get_by_role("button", name="Open two_vs_two").click()
    page.get_by_role("button", name="Duplicate and edit").click()
    page.get_by_test_id("skill-3-browser_spark").click()  # paperina
    page.get_by_role("button", name="Try in battle →").click()

    expect(page.get_by_test_id("current-unit")).to_have_text("paperina")
    page.get_by_role("button", name=re.compile("^Scintilla")).click()
    page.get_by_test_id("cell-1-1").click()
    expect(
        page.get_by_text("paperina deals 1 damage to pippo. HP left: 3.")
    ).to_be_visible()


def test_scenario_editor_saves_and_plays_a_changed_copy(page, user_files):
    page.get_by_role("tab", name="Scenarios").click()
    page.get_by_role("button", name="Open two_vs_two").click()
    expect(page.get_by_text("project scenario, read only")).to_be_visible()
    page.get_by_role("button", name="Duplicate and edit").click()
    page.get_by_label("HP at start").first.fill("2")  # pippo
    page.get_by_role("button", name="Save to user/scenarios").click()
    expect(
        page.get_by_text("Saved to user/scenarios/two_vs_two_copy.json.")
    ).to_be_visible()
    saved = json.loads(user_files["scenario"].read_text())
    assert saved["units"][0]["current_hp"] == 2

    page.get_by_role("button", name="Try in battle →").click()
    expect(page.get_by_test_id("cell-1-1")).to_contain_text("2/4 HP")
    expect(
        page.get_by_text("Close quarters (copy) · 2 versus 2 · 5 × 4 grid")
    ).to_be_visible()


def test_scenario_editor_shows_rule_errors(page, user_files):
    page.get_by_role("tab", name="Scenarios").click()
    page.get_by_role("button", name="Open two_vs_two").click()
    page.get_by_role("button", name="Duplicate and edit").click()
    page.get_by_label("x", exact=True).nth(1).fill("1")  # pluto onto pippo's cell
    page.get_by_label("y", exact=True).nth(1).fill("1")
    page.get_by_role("button", name="Try in battle →").click()
    expect(page.locator(".notice.error")).to_contain_text(
        "units[1].position: same cell as units[0]"
    )
    expect(page.get_by_role("tab", name="Scenarios")).to_have_attribute(
        "aria-selected", "true"
    )


def test_skill_editor_shows_validation_errors(page, user_files):
    page.get_by_role("tab", name="Skills").click()
    page.get_by_label("ID (file name)").fill("Browser Spark")
    page.get_by_role("button", name="Save to user/skills").click()
    expect(page.locator(".notice.error")).to_contain_text(
        "id: String should match pattern"
    )
    assert not user_files["skill"].exists()


def test_two_pages_are_independent(page, server_url):
    other = page.context.new_page()
    other.goto(server_url)
    expect(other.get_by_test_id("current-unit")).to_have_text("paperina")
    page.get_by_role("button", name="End turn →", exact=True).click()
    expect(page.get_by_test_id("current-unit")).to_have_text("paperino")
    expect(other.get_by_test_id("current-unit")).to_have_text("paperina")
    other.get_by_role("button", name=re.compile("^Attack")).click()
    other.get_by_test_id("cell-1-1").click()
    expect(other.get_by_test_id("cell-1-1")).to_contain_text("2/4 HP")
    expect(page.get_by_test_id("cell-1-1")).to_contain_text("4/4 HP")
    other.close()


def test_mobile_layout_and_distinct_colors(page):
    colors = [
        page.get_by_test_id(cell).evaluate(
            "el => getComputedStyle(el).getPropertyValue('--unit-color')"
        )
        for cell in ["cell-1-1", "cell-1-2", "cell-2-1", "cell-2-2"]
    ]
    assert len(set(colors)) == 4
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.get_by_role("button", name="End turn →", exact=True).click()
    expect(page.get_by_test_id("current-unit")).to_have_text("paperino")
