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

    p.click("#uk-open")
    p.wait_for_selector("#uk-map .pin")
    p.fill("#uk-q", "Scotland wind")
    p.click("#uk-change")
    assert "Library version" in p.inner_text("#uk-details")
    chosen=p.inner_text("#uk-id")
    p.click("#can-open")
    assert p.input_value("#day")=="20261109"
    p.click("#uk-open")
    p.reload()
    p.wait_for_selector("#uk-map .pin")
    assert p.inner_text("#uk-id")==chosen
    assert p.input_value("#uk-q")=="Scotland wind"
    p.click("#uk-reset")
    p.select_option("#uk-level","Red")
    assert p.inner_text("#uk-now").startswith("Red")
    p.fill("#uk-q","no_such_place")
    assert "No matches" in p.inner_text("#uk-count")
    p.click("#uk-reset")
    assert p.evaluate("innerWidth>=document.documentElement.scrollWidth")
