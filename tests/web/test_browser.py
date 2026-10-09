"""Optional end-to-end checks: install Playwright and Chromium to run these."""

import json
import os
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

import pytest

playwright_api = pytest.importorskip("playwright.sync_api")
expect = playwright_api.expect


@pytest.fixture
def arena_url(tmp_path):
    content = tmp_path / "content"
    for kind in ("skills", "scenarios", "statuses", "zones"):
        (content / kind).mkdir(parents=True)
    skill = {
        "schema": 1,
        "id": "pulse",
        "name": "Pulse",
        "max_distance": 5,
        "effects": [
            {
                "on": {"type": "units", "side": ["enemy"]},
                "effect": {"type": "damage", "power": 1000},
            }
        ],
    }
    scenario = {
        "schema": 1,
        "id": "fresh_arena",
        "name": "Fresh arena",
        "board": {"width": 4, "height": 4},
        "units": [
            {
                "id": "alpha",
                "team": "player",
                "position": {"x": 0, "y": 1},
                "stats": {
                    "max_hp": 20,
                    "movement_range": 3,
                    "attack": 10,
                    "defence": 0,
                    "speed": 20,
                    "crit_chance": 0,
                },
                "skills": ["pulse"],
            },
            {
                "id": "omega",
                "team": "opponent",
                "position": {"x": 3, "y": 1},
                "stats": {
                    "max_hp": 20,
                    "movement_range": 3,
                    "attack": 10,
                    "defence": 0,
                    "speed": 10,
                    "crit_chance": 0,
                },
                "skills": ["pulse"],
            },
        ],
    }
    (content / "skills/pulse.json").write_text(json.dumps(skill))
    (content / "scenarios/fresh_arena.json").write_text(json.dumps(scenario))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {
        **os.environ,
        "ARENA_TEST_CONTENT": str(content),
        "ARENA_TEST_USER": str(tmp_path / "user"),
    }
    code = (
        "import os; from pathlib import Path; import uvicorn; from src.web.app import create_app; uvicorn.run(create_app(Path(os.environ['ARENA_TEST_CONTENT']),Path(os.environ['ARENA_TEST_USER'])),host='127.0.0.1',port="
        + str(port)
        + ")"
    )
    process = subprocess.Popen(
        [sys.executable, "-c", code],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                urlopen(url, timeout=1).close()
                break
            except URLError:
                if process.poll() is not None:
                    pytest.fail("Arena server failed to start")
                time.sleep(0.1)
        else:
            pytest.fail("Arena server timed out")
        yield url
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.fixture
def page(arena_url):
    with playwright_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1440, "height": 1000}, reduced_motion="reduce"
        )
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(arena_url)
        expect(page.locator("#actor-name")).to_have_text("alpha")
        yield page
        browser.close()
        assert not errors


def confirm(page):
    page.locator('#confirm-dialog button[value="confirm"]').click()


def test_move_preview_skill_ko_reset_and_independent_tabs(page, arena_url):
    page.locator("#settings").click()
    page.locator("#reduced").uncheck()
    page.locator("#fast").check()
    page.get_by_role("button", name="Fatto", exact=True).click()
    other = page.context.new_page()
    other.goto(arena_url)
    expect(other.locator("#actor-name")).to_have_text("alpha")
    page.locator('[data-action="move"]').click()
    board = page.locator("#board")
    board.focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator("#coordinates")).to_contain_text("1, 0")
    page.keyboard.press("Enter")
    expect(page.locator("#log")).to_contain_text("(1, 0)")
    expect(page.locator('[data-action="move"]')).to_be_disabled()
    expect(other.locator('[data-action="move"]')).to_be_enabled()
    page.locator('[data-action="pulse"]').click()
    board.focus()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowDown")
    expect(page.locator("#hint")).to_contain_text("danni")
    page.keyboard.press("Enter")
    expect(page.locator("#outcome")).to_contain_text("Vince la squadra I")
    expect(page.locator("#end-turn")).to_be_disabled()
    expect(page.locator("#log")).to_contain_text("knocked out")
    page.locator("#again").click()
    confirm(page)
    expect(page.locator("#outcome")).to_be_hidden()
    expect(page.locator('[data-action="move"]')).to_be_enabled()
    expect(page.locator("#log")).not_to_contain_text("knocked out")


def test_create_skill_in_form_assign_in_draft_and_play(page):
    page.locator("#workshop-tab").click()
    page.locator("#new-content").click()
    page.get_by_label("Identificatore", exact=True).fill("custom_pulse")
    page.get_by_label("Nome", exact=True).fill("Custom pulse")
    page.get_by_label("Effetti / 0 / Effetto / Potenza (%)", exact=True).fill("1000")
    page.get_by_label("Distanza massima", exact=True).fill("5")
    page.locator("#save-content").click()
    expect(page.locator("#toast")).to_contain_text("Salvato")
    page.locator('[data-kind="scenarios"]').click()
    page.locator('[data-id="fresh_arena"]').click()
    page.locator("#duplicate").click()
    page.locator("#code-mode").check()
    draft = json.loads(page.locator("#json-editor").input_value())
    draft["units"][0]["skills"] = ["custom_pulse"]
    page.locator("#json-editor").fill(json.dumps(draft))
    page.locator("#save-content").click()
    expect(page.locator("#toast")).to_contain_text("Salvato")
    page.locator("#try-content").click()
    confirm(page)
    expect(page.locator("#arena-view")).to_be_visible()
    expect(page.locator('[data-action="custom_pulse"]')).to_contain_text("Custom pulse")
    page.locator('[data-action="custom_pulse"]').click()
    board = page.locator("#board")
    # Pointer hit-testing on the rendered isometric target at (3,1).
    rect = board.bounding_box()
    size = min((rect["width"] - 65) / 8, (rect["height"] - 105) / (8 * 0.51), 58)
    board.click(
        position={
            "x": rect["width"] / 2 + 2 * size,
            "y": rect["height"] * 0.5 + size * 0.51,
        }
    )
    expect(page.locator("#outcome")).to_contain_text("Vince la squadra I")


def test_mobile_layout_sound_settings_and_errors(page):
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#sound").click()
    expect(page.locator("#sound")).to_have_attribute("aria-pressed", "true")
    page.locator("#settings").click()
    page.locator("#fast").check()
    page.get_by_role("button", name="Fatto", exact=True).click()
    page.locator("#end-turn").click()
    expect(page.locator("#turn-label")).to_have_text("TURNO 02")
    expect(page.locator("#log")).to_contain_text("alpha ends the turn")
    page.locator("#workshop-tab").click()
    page.locator("#new-content").click()
    page.get_by_label("Identificatore", exact=True).fill("invalid id")
    page.get_by_label("Nome", exact=True).fill("Invalid")
    page.locator("#save-content").click()
    expect(page.locator("#editor-error")).to_contain_text("ID:")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
