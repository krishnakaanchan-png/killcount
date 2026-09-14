from __future__ import annotations

import argparse
import asyncio
import json
import shutil
from pathlib import Path

from playwright.async_api import async_playwright


async def verify(url: str, store: Path) -> None:
    output = Path(".build/ui")
    output.mkdir(parents=True, exist_ok=True)
    run_id = None
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel="msedge", headless=True)
        page = await browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            await page.goto(url)
            await page.locator("#new-run").click()
            await page.locator("#input-kind").select_option("source")
            await page.locator("#new-module").fill("ui_sample")
            await page.locator("#new-source").fill("def increment(value):\n    return value + 1\n")
            await page.locator("#new-suite").fill("import ui_sample\ndef test_increment():\n    assert ui_sample.increment(2) == 3\n")
            async with page.expect_response(lambda response: response.url.endswith("/api/runs") and response.request.method == "POST") as created:
                await page.locator("#new-form").get_by_role("button", name="Freeze evaluation").click()
            creation = await created.value
            creation_data = await creation.json()
            assert creation.status == 201, creation_data
            run_id = creation_data["id"]
            await page.locator("#module-title").filter(has_text="ui_sample.py").wait_for()
            await page.locator("#submit").click()
            await page.locator("#notice").filter(has_text="Execution complete").wait_for(timeout=90000)
            await page.locator("#finalize").click()
            async with page.expect_response(lambda response: response.url.endswith("/finalize"), timeout=90000) as finalized:
                await page.locator("#lock-dialog").get_by_role("button", name="Lock & finalize").click()
            assert (await finalized.value).status == 200
            await page.locator("#notice").filter(has_text="Execution complete").wait_for(timeout=90000)
            await page.locator('[data-view="evidence"]').click()
            await page.locator(".fault-row").first.click()
            await page.locator(".fault-detail:not([hidden])").get_by_role("button", name="Review finding").click()
            await page.locator("#reviewer").fill("Automated UI verification")
            await page.locator("#review-comment").fill("Synthetic workflow check; not a customer observation")
            async with page.expect_response(lambda response: response.url.endswith("/reviews")) as reviewed:
                await page.locator("#review-form").get_by_role("button", name="Record decision").click()
            review_response = await reviewed.value
            assert review_response.status == 200, await review_response.text()
            await page.locator("#notice").filter(has_text="Review recorded").wait_for()
            detail = await page.request.get(f"{url}/api/runs/{run_id}")
            payload = await detail.json()
            assert payload["reviews"][0]["reviewer"] == "Automated UI verification"
            assert payload["metadata"]["state"] == "final"
            await page.locator("#export-format").select_option("suite")
            async with page.expect_download() as downloaded:
                await page.locator("#export").click()
            await (await downloaded.value).save_as(output / "candidate.py")
            checks = []
            for width in (1440, 768, 390, 320):
                await page.set_viewport_size({"width": width, "height": 1000})
                for view in ("evidence", "suite", "trace", "scope"):
                    await page.locator(f'[data-view="{view}"]').click()
                    result = await page.evaluate("""() => ({overflow: document.documentElement.scrollWidth > innerWidth,
                        brokenImages: [...document.images].filter(image => image.offsetWidth && !image.naturalWidth).length})""")
                    assert not result["overflow"], (width, view, result)
                    assert result["brokenImages"] == 0, (width, view, result)
                    checks.append({"width": width, "view": view, **result})
                await page.locator('[data-view="evidence"]').click()
                await page.screenshot(path=str(output / f"review-{width}.png"), full_page=True)
            assert not errors, errors
            (output / "verification.json").write_text(json.dumps({"checks": checks, "javascript_errors": errors,
                                                                  "workflows": ["create", "submit", "finalize", "review", "export"],
                                                                  "synthetic_run_removed": True}, indent=2), encoding="utf-8")
            print("Verified create, submit, finalize, review, export and all four views at 320/390/768/1440px.")
        finally:
            await browser.close()
            if run_id and (store / run_id).is_dir():
                shutil.rmtree(store / run_id)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    parser.add_argument("--store", type=Path, default=Path(".testguard"))
    arguments = parser.parse_args()
    asyncio.run(verify(arguments.url.rstrip("/"), arguments.store))