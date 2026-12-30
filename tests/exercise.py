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
    assert p.is_visible("#britain a[href='https://library.metoffice.gov.uk/']")
    p.click("#uk-intro a")
    p.wait_for_selector("#uk-map .pin")
    assert p.input_value("#uk-track") == "family"
    assert "2025-01-01" in p.inner_text("#uk-stamp")
    archive_url = "https://digital.nmla.metoffice.gov.uk/"
    source = p.locator("#uk-links a").first
    assert source.get_attribute("href") == archive_url + "IO_a295c89d-e63d-4dfd-aa3d-28ff314befd0/"
    p.click("#uk-next")
    assert "added · Ice" in p.inner_text("#uk-details")
    assert source.get_attribute("href") == archive_url + "IO_e8b0a607-24a4-4907-9543-5ab4f2d06ee4/"
    p.click("#uk-next")
    assert "2025-01-05" in p.inner_text("#uk-stamp")
    assert source.get_attribute("href") == archive_url + "IO_33d9c276-93f1-4df2-91cf-fb7af6548b34/"
    filename = p.inner_text("#uk-id") + ".pdf"
    p.fill("#uk-q", filename)
    assert p.input_value("#uk-track") == ""
    assert "version 3 of 3" in p.inner_text("#uk-details")
    assert "20250101" in p.inner_text("#uk-folder")
    assert p.evaluate("innerWidth>=document.documentElement.scrollWidth")
    p.click("#uk-reset")
    assert source.get_attribute("href").startswith(archive_url + "SO_")
    assert p.evaluate("innerWidth>=document.documentElement.scrollWidth")
    p.click("#polar-open")
    p.wait_for_function("!document.getElementById('polar-status').textContent.startsWith('Reading')")
    assert p.is_visible("#polar")
    p.wait_for_selector("#polar-history-body")
    assert p.locator("#polar-map path").count() >= 3
    original = p.inner_text("#polar-record")
    p.click("#polar-forward")
    assert p.inner_text("#polar-record") != original
    p.click("#polar-back")
    assert p.inner_text("#polar-record") == original
    p.select_option("#polar-month", "2022-12")
    assert p.inner_text("#polar-record") != original
    assert p.inner_text("#polar-record") in p.locator("#polar-cap").get_attribute("href")
    p.click("#polar-snow")
    assert "1.5 metres" in p.inner_text("#polar-troms")
    p.click("#polar-forecast")
    assert "cancelled" in p.inner_text("#polar-finnmark")
    assert p.evaluate("innerWidth>=document.documentElement.scrollWidth")
    if p.is_visible("#polar-ready"):
        assert p.locator("#polar-grid button").count() == 24
    else:
        assert "No verified check" in p.inner_text("#polar-status")
    p.click("#can-open")
    p.wait_for_selector(ready)
    assert p.is_visible("#canada") and not p.is_visible("#polar")
    assert "view=polar" not in p.url


def polar_fixture(p, url):
    first,second,third=("2026-12-19T10:00:00Z","2026-12-19T10:43:00Z","2026-12-20T11:00:00Z")
    samples=[dict(at=first,sent=[first]),dict(at=second,sent=[]),dict(at=third,sent=[])]
    doc=dict(checked=third,count=0,samples=samples,status="upstream",last_attempt="2026-12-20T13:00:00Z")
    p.route("**/data/polar.json",lambda r:r.fulfill(json=doc))
    p.goto(url+"?view=polar")
    p.wait_for_selector("#polar-ready")
    assert "Check failed" in p.inner_text("#polar-status")
    assert "0 alerts" in p.inner_text("#polar-count")
    p.click("#polar-active")
    assert "1 alert" in p.inner_text("#polar-count")
    assert "Alert issued" in p.inner_text("#polar-times")
    p.select_option("#polar-sample","1")
    assert "Lower count" in p.inner_text("#polar-delta")
    p.click("#polar-next")
    assert "2026-12-20" in p.inner_text("#polar-count")
    p.locator("#polar-grid button").first.click()
    assert "No check" in p.inner_text("#polar-count")
    p.reload()
    p.wait_for_selector("#polar-ready")
    assert "No check" in p.inner_text("#polar-count")
    assert p.evaluate("innerWidth>=document.documentElement.scrollWidth")
    p.wait_for_selector("#polar-history-body")
    p.select_option("#polar-month","2022-12")
    p.click("#polar-forward")
    selected = p.inner_text("#polar-record")
    assert selected in p.url and "#polar-history" in p.url
    p.add_init_script("""const originalFetch = window.fetch.bind(window);
      window.fetch = async (...args) => {
        const response = await originalFetch(...args);
        if (String(args[0]).includes('polar-archive.json'))
          await new Promise(done => setTimeout(done, 650));
        return response;
      }""")
    p.reload()
    p.wait_for_selector("#polar-ready")
    p.wait_for_selector("#polar-history-body")
    assert p.inner_text("#polar-record") == selected
    assert p.input_value("#polar-month") == "2022-12"
    assert selected in p.url and "#polar-history" in p.url
    assert p.evaluate("innerWidth>=document.documentElement.scrollWidth")
