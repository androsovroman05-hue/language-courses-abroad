"""Полный пользовательский сценарий в Chromium. Установка описана в README."""

import os
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from portal.server import create_server


def exercise(browser, url):
    page = browser.new_page(
        viewport={"width": 1366, "height": 975}, timezone_id="Europe/Moscow", locale="ru-RU"
    )
    problems = []
    page.on("pageerror", lambda e: problems.append(str(e)))
    page.on("dialog", lambda dialog: dialog.accept())
    page.set_default_timeout(6200)
    page.goto(url, wait_until="networkidle")
    loc = page.locator

    def click(a):
        loc(f'[data-a="{a}"]').first.click()

    def nav(a):
        loc(f'nav [data-a="{a}"]').click()

    def fill(name, val):
        loc(f'[name="{name}"]').fill(val)

    def close():
        page.keyboard.press("Escape")
        expect(loc("dialog")).not_to_be_visible()

    def switch():
        click("profile")
        loc("dialog [data-a=demo]").click()
        expect(loc("dialog")).not_to_be_visible()

    def course(cid):
        loc(f'.more[data-id="{cid}"]').click()
        expect(loc("dialog")).to_be_visible()

    expect(loc(".card")).to_have_count(12)
    assert page.evaluate("Array.from(document.images).every(i=>i.complete&&i.naturalWidth)")
    fill("q", "Барселона")
    loc("#searchbar button").click()
    expect(loc(".card")).to_have_count(1)
    click("filters")
    loc("[name=level]").select_option("A2")
    fill("price", "540")
    loc("#filters .primary").click()
    expect(loc(".chips")).to_contain_text("A2")
    click("heart")
    expect(loc(".liked")).to_have_count(1)
    page.reload(wait_until="networkidle")
    nav("fav")
    expect(loc(".card")).to_have_count(1)
    click("compareOne")
    nav("catalog")
    expect(loc(".card")).to_have_count(12)
    loc('[data-a=compareOne][data-id="1"]').click()
    nav("compare")
    expect(loc(".comparison")).to_contain_text("Барселоне")
    expect(loc(".comparison")).to_contain_text("Лондоне")
    course(2)
    loc("#seats").select_option("2")
    expect(loc("#total")).to_have_text("1 080 €")
    fill("note", "Хочу учиться вместе с другом.")
    loc("#reserve .primary").click()
    expect(loc("#modalName")).to_have_text("Места зарезервированы")
    loc("dialog [data-a=bookings]").click()
    expect(loc(".booking")).to_contain_text("На рассмотрении")
    nav("catalog")
    course(2)
    expect(loc("#availability")).to_have_text("Свободно 1 из 3 мест")
    close()
    switch()
    click("receipt")
    expect(loc("dialog")).to_contain_text("вместе с другом")
    fill("comment", "Два места закреплены за вами.")
    loc("[value=confirmed]").click()
    expect(loc("dialog .badge")).to_have_text("Подтверждена")
    close()
    with page.expect_download() as downloaded:
        loc('a[href="/api/bookings.csv"]').click()
    assert "Подтверждена" in downloaded.value.path().read_text(encoding="utf-8-sig")
    nav("catalog")
    click("create")
    fill("title", "Тестовая программа")
    fill("school", "Тестовая школа")
    fill("price", "654")
    fill("description", "Набор для тестирования")
    loc("#courseForm .primary").click()
    expect(loc(".card")).to_have_count(13)
    course(13)
    click("edit")
    fill("price", "655")
    loc("#courseForm .primary").click()
    expect(loc(".card").last).to_contain_text("655")
    course(13)
    click("archive")
    expect(loc(".card")).to_have_count(12)
    click("archiveTab")
    expect(loc(".card")).to_have_count(1)
    course(13)
    click("delete")
    expect(loc(".empty")).to_be_visible()
    switch()
    expect(loc(".card")).to_have_count(12)
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.body.scrollWidth") == 390
    nav("bookings")
    click("receipt")
    expect(loc(".history")).to_have_count(2)
    expect(loc("dialog")).to_contain_text("закреплены")
    click("cancel")
    expect(loc(".booking")).to_contain_text("Отменена")
    nav("catalog")
    course(2)
    expect(loc("#availability")).to_have_text("Свободно 3 из 3 мест")
    close()
    click("profile")
    click("logout")
    click("register")
    fill("name", "Новый студент")
    fill("email", "reader@example.test")
    fill("password", "student-test")
    loc("#login .primary").click()
    expect(loc(".card")).to_have_count(12)
    nav("bookings")
    expect(loc(".booking")).to_have_count(0)
    expect(loc(".empty")).to_be_visible()
    assert not problems, problems
    print("UI: OK")


def main():
    with tempfile.TemporaryDirectory() as directory:
        with create_server(Path(directory) / "test.sqlite3", 0) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(executable_path=os.getenv("LINGUA_CHROMIUM"))
                    exercise(browser, f"http://127.0.0.1:{server.server_port}")
                    browser.close()
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
