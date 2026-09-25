"""Optional real-browser checks: uv run --with playwright python -m pytest tests/gui/test_browser.py."""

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
    page.get_by_role("button", name="Ispeziona pippo", exact=True).click()
    expect(page.get_by_test_id("selected-unit")).to_have_text("pippo")
    expect(page.get_by_test_id("current-unit")).to_have_text("paperina")
    page.get_by_role("button", name=re.compile("^Muovi")).click()
    expect(page.get_by_test_id("cell-2-0")).to_have_class(re.compile("reachable"))
    page.get_by_test_id("cell-2-0").click()
    expect(page.get_by_test_id("cell-2-0")).to_contain_text("paperina")
    expect(page.get_by_role("button", name=re.compile("^Muovi"))).to_be_disabled()
    expect(page.get_by_text("paperina: (2, 1) → (2, 0).", exact=True)).to_be_visible()
    page.get_by_role("button", name="Fine turno →", exact=True).click()
    expect(page.get_by_test_id("current-unit")).to_have_text("paperino")


def test_complete_battle_ko_and_reset(page):
    for target, next_actor in [
        ("cell-1-1", "paperino"),
        ("cell-1-2", "pippo"),
        ("cell-2-1", "pluto"),
        ("cell-2-2", "paperina"),
    ]:
        page.get_by_role("button", name=re.compile("^Attacca")).click()
        expect(page.get_by_test_id(target)).to_have_class(re.compile("targetable"))
        page.get_by_test_id(target).click()
        expect(page.get_by_role("button", name=re.compile("^Attacca"))).to_be_disabled()
        page.get_by_role("button", name="Fine turno →", exact=True).click()
        expect(page.get_by_test_id("current-unit")).to_have_text(next_actor)
    page.get_by_role("button", name=re.compile("^Attacca")).click()
    page.get_by_test_id("cell-1-1").click()
    expect(page.get_by_test_id("cell-1-1")).to_contain_text("KO")
    expect(page.locator(".victory")).to_have_count(0)
    page.get_by_role("button", name=re.compile("^Muovi")).click()
    expect(page.get_by_test_id("cell-1-1")).not_to_have_class(re.compile("reachable"))
    page.get_by_role("button", name="Fine turno →", exact=True).click()
    expect(page.get_by_test_id("current-unit")).to_have_text("paperino")
    page.get_by_role("button", name=re.compile("^Attacca")).click()
    page.get_by_test_id("cell-1-2").click()
    expect(page.locator(".victory")).to_contain_text("Battaglia conclusa")
    expect(page.get_by_role("button", name="Fine turno →", exact=True)).to_be_disabled()
    page.get_by_role("button", name="Ispeziona pippo", exact=True).click()
    expect(page.locator(".inspector")).to_contain_text("KO · OSTACOLO")
    page.get_by_role("button", name="Riavvia scenario", exact=True).click()
    page.get_by_role("button", name="Conferma riavvio", exact=True).click()
    expect(
        page.get_by_text("In attesa della prima azione.", exact=True)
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
        page.get_by_text("paperina infligge 4 danni a pippo. HP rimasti: 0.")
    ).to_be_visible()
    expect(page.get_by_role("button", name=re.compile("^Heal"))).to_be_disabled()


@pytest.fixture
def browser_skill_file():
    # The server saves in the real user/skills/: remove the test's file around it
    path = ROOT / "user" / "skills" / "browser_spark.json"
    path.unlink(missing_ok=True)
    yield path
    path.unlink(missing_ok=True)


def test_skill_editor_creates_assigns_and_tries_a_skill(page, browser_skill_file):
    # The tab opens on the form of a new skill
    page.get_by_role("tab", name="Abilità").click()
    page.get_by_label("ID (nome del file)").fill("browser_spark")
    page.get_by_label("Nome", exact=True).fill("Scintilla")
    page.get_by_role("button", name="Salva in user/skills").click()
    expect(
        page.get_by_text("Salvata in user/skills/browser_spark.json")
    ).to_be_visible()
    assert browser_skill_file.is_file()
    page.get_by_test_id("assign-paperina-browser_spark").click()
    page.get_by_role("button", name="Prova in battaglia →").click()
    expect(page.get_by_test_id("current-unit")).to_have_text("paperina")
    page.get_by_role("button", name=re.compile("^Scintilla")).click()
    page.get_by_test_id("cell-1-1").click()
    expect(
        page.get_by_text("paperina infligge 1 danni a pippo. HP rimasti: 3.")
    ).to_be_visible()


def test_skill_editor_shows_validation_errors(page, browser_skill_file):
    page.get_by_role("tab", name="Abilità").click()
    page.get_by_label("ID (nome del file)").fill("Browser Spark")
    page.get_by_role("button", name="Salva in user/skills").click()
    expect(page.locator(".notice.error")).to_contain_text(
        "id: String should match pattern"
    )
    assert not browser_skill_file.exists()


def test_two_pages_are_independent(page, server_url):
    other = page.context.new_page()
    other.goto(server_url)
    expect(other.get_by_test_id("current-unit")).to_have_text("paperina")
    page.get_by_role("button", name="Fine turno →", exact=True).click()
    expect(page.get_by_test_id("current-unit")).to_have_text("paperino")
    expect(other.get_by_test_id("current-unit")).to_have_text("paperina")
    other.get_by_role("button", name=re.compile("^Attacca")).click()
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
    page.get_by_role("button", name="Fine turno →", exact=True).click()
    expect(page.get_by_test_id("current-unit")).to_have_text("paperino")
