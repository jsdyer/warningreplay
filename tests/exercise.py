ready = "#zones .zone"


def check(p, w):
    p.select_option("#day", "20261208")
    p.wait_for_function(
        "document.querySelector('#group option[value=\"CWTO|snowfall\"]')!==null"
    )
    p.select_option("#group", "CWTO|snowfall")
    p.wait_for_selector(ready)
    p.click("#next")
    assert p.input_value("#step") == "1"
    p.click("#lang")
    assert "FR" in p.inner_text("#body")
    p.click("#play")
    p.wait_for_function("Number(document.getElementById('step').value)>1")
    p.click("#play")
    i = p.input_value("#step")
    p.reload()
    p.wait_for_selector(ready)
    assert p.input_value("#step") == i

    p.click("#find summary")
    p.fill("#history","2026-11-09")
    a=p.locator("#matches a").first
    assert "20261109" in a.get_attribute("href")
    a.click()
    p.wait_for_selector(ready)
    assert p.input_value("#day")=="20261109"
