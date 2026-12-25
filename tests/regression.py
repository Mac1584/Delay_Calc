"""Run with Python 3.10+ and Playwright: python tests/regression.py [--url URL].
Install once: pip install playwright && python -m playwright install chromium.
Optional CHROMIUM_EXECUTABLE selects an installed Chromium.
No third-party network services are needed: the delay geocoder is mocked.
"""
import argparse
import csv
import io
import math
import os
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

CASES=[]
def case(name):
    def register(fn):
        CASES.append((name,fn))
        return fn
    return register

def text(page, selector):
    return page.locator(selector).inner_text()

def number(page, selector):
    return float(text(page, selector).replace(",","").replace("ms","").strip())

def near(actual, expected, tolerance=.05):
    assert abs(actual-expected)<=tolerance, f"{actual} != {expected} (±{tolerance})"

def responsive(page):
    for width in (1440,768,390,320):
        page.set_viewport_size({"width":width,"height":900})
        result=page.evaluate("""() => ({
            over:document.documentElement.scrollWidth>innerWidth+1,
            duplicate:[...document.querySelectorAll('[id]')].map(e=>e.id).filter((id,i,a)=>a.indexOf(id)!==i),
            unlabelled:[...document.querySelectorAll('input,select,textarea')].filter(e=>e.offsetParent&&!e.labels?.length&&!e.hasAttribute('aria-label')).map(e=>e.id)
        })""")
        assert not result["over"] and not result["duplicate"] and not result["unlabelled"], (width,result)
    page.keyboard.press("Tab")
    assert page.locator(".wuw-skip").evaluate("el => el===document.activeElement")

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

def run():
    cli=argparse.ArgumentParser()
    cli.add_argument("--url",help="Test an existing URL instead of the repository's local server.")
    args=cli.parse_args()
    server=None
    if args.url:
        url=args.url
    else:
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(QuietHandler,directory=str(Path(__file__).resolve().parents[1])))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        url=f"http://127.0.0.1:{server.server_port}/"
    failures=[]
    try:
        with sync_playwright() as p:
            executable=os.environ.get("CHROMIUM_EXECUTABLE")
            browser=p.chromium.launch(executable_path=executable, args=["--no-sandbox"] if executable else [])
            for index,(name,test) in enumerate(CASES,1):
                context=browser.new_context(viewport={"width":1440,"height":900},accept_downloads=True,permissions=["clipboard-read","clipboard-write"])
                page=context.new_page()
                errors=[]
                page.on("pageerror",lambda error:errors.append(str(error)))
                try:
                    page.goto(url,wait_until="domcontentloaded")
                    test(page)
                    assert not errors,errors
                    print(f"PASS {index:02d} {name}",flush=True)
                except Exception as e:
                    failures.append(name)
                    print(f"FAIL {index:02d} {name}: {e}",flush=True)
                finally:
                    context.close()
            browser.close()
    finally:
        if server: server.shutdown()
    print(f"{len(CASES)-len(failures)}/{len(CASES)} passed")
    if failures: raise SystemExit(1)

def total(p,path): return number(p,f"#summary-{path} .total")
def setfield(p,path,key,value):
    el=p.locator(f"#{path}-{key}")
    if el.evaluate("el=>el.tagName")== "SELECT": el.select_option(str(value))
    else: el.fill(str(value))
def example(p): p.click("#load-example")
def csv_rows(p):
    with p.expect_download() as event:p.click("#export")
    return list(csv.DictReader(io.StringIO(Path(event.value.path()).read_text(encoding="utf-8-sig"))))
def lookup(p,end,query):
    setfield(p,"A",f"endpoint-{end}Address",query)
    p.click(f'[data-action="lookup"][data-path="A"][data-end="{end}"]')

@case("Baseline: two identical GEO/HEVC paths")
def baseline(p):
    near(total(p,"A"),475);near(total(p,"B"),475);assert "match" in text(p,"#difference-label").lower()

@case("GEO versus fiber example, common chart scale")
def geo_fiber(p):
    example(p)
    expected=175+1609.344*1.25/(299792.458*.65)*1000
    near(total(p,"B"),expected);assert "Path B" in text(p,"#difference-label")
    tracks=p.locator(".latency-track").evaluate_all("els=>els.map(el=>[...el.children].reduce((sum,ch)=>sum+parseFloat(ch.style.width),0))")
    near(tracks[0],100,.001);near(tracks[1],expected/475*100,.001)

@case("Satellite presets: GEO and LEO")
def satellites(p):
    setfield(p,"B","transport","leo");near(total(p,"B"),235);setfield(p,"B","transport","geo");near(total(p,"B"),475)

@case("Internet local, regional, long distance presets")
def internet(p):
    setfield(p,"B","transport","internet")
    for profile,expected in [("local",190),("regional",205),("long",235)]:
        setfield(p,"B","internetProfile",profile);near(total(p,"B"),expected)

@case("Microwave propagation at 99% of light speed")
def microwave(p):
    setfield(p,"B","transport","microwave");near(total(p,"B"),175+1609.344/(.99*299792.458)*1000)

@case("Codec presets plus measured encode, decode, display overrides")
def codec(p):
    setfield(p,"A","encoder","avc");near(total(p,"A"),425)
    setfield(p,"A","encoder","jpegxs");near(total(p,"A"),331)
    setfield(p,"A","encodeMs",12);setfield(p,"A","decodeMs",5);setfield(p,"A","displayMs",20);near(total(p,"A"),337)

@case("Fiber route factor and distance unit preservation")
def distance_unit(p):
    example(p);old=total(p,"B");setfield(p,"A","endpoint-unit","km")
    near(float(p.locator("#A-endpoint-distance").input_value()),1609.344,1e-6);near(total(p,"B"),old)
    p.locator("#controls-B .advanced summary").click();setfield(p,"B","routeFactor",2);near(total(p,"B"),175+1609.344*2/(.65*299792.458)*1000)

@case("Coordinate great-circle distance")
def coordinates(p):
    example(p);setfield(p,"A","endpoint-method","latlon")
    for key,value in [("sourceLat",0),("sourceLon",0),("destinationLat",0),("destinationLon",1)]:setfield(p,"A","endpoint-"+key,value)
    near(total(p,"B"),175+(math.pi/180*6371.0088)*1.25/(.65*299792.458)*1000)

@case("Linked and separate endpoints")
def linkage(p):
    example(p);p.uncheck("#linked");setfield(p,"B","endpoint-distance",2000);near(total(p,"B"),195.6)
    p.check("#linked");assert p.locator("#B-endpoint-distance").count()==0;near(total(p,"B"),185.3)

@case("Custom measured transport override and restore calculation")
def overrides(p):
    example(p);setfield(p,"B","transportDelay",40);near(total(p,"B"),215);assert "User entered" in text(p,"#B-transportDelay-source")
    p.click('[data-action="calculated"][data-path="B"]');near(total(p,"B"),185.3)
    setfield(p,"B","transport","custom");setfield(p,"B","transportName","Measured link");setfield(p,"B","transportDelay",25);near(total(p,"B"),200)

@case("Frame-rate-aware comparison and CSV precision")
def frames(p):
    example(p);p.select_option("#frame-rate","29.97");assert "29.97 fps" in text(p,"#difference")
    rows=csv_rows(p);assert len(rows)==2
    for row in rows:
        near(float(row["Frame rate fps"]),30000/1001,1e-10)
        near(float(row["Total latency frames"]),float(row["Total latency ms"])/1000*30000/1001,1e-10)
    near(float(rows[0]["Absolute difference ms"]),float(rows[0]["Total latency ms"])-float(rows[1]["Total latency ms"]),1e-9)

@case("Copy A to B and independent/global reset")
def reset(p):
    example(p);setfield(p,"A","encoder","jpegxs");p.click("#copy");near(total(p,"A"),total(p,"B"))
    p.click('[data-action="reset"][data-path="B"]');near(total(p,"B"),475)
    p.select_option("#frame-rate","25");p.click("#reset-all");near(total(p,"A"),475);near(total(p,"B"),475)
    assert p.locator("#frame-rate").input_value()=="60" and p.locator("#linked").is_checked()

@case("Invalid settings disable CSV; repair restores result")
def invalid(p):
    setfield(p,"A","encodeMs",-1);assert p.locator("#export").is_disabled();assert "—" in text(p,"#summary-A .total")
    setfield(p,"A","encodeMs",150);assert p.locator("#export").is_enabled();near(total(p,"A"),475)

@case("Mocked address lookup success, failure, and coordinates fallback")
def geocoder(p):
    def mock(route):
        from urllib.parse import urlsplit,parse_qs
        address=parse_qs(urlsplit(route.request.url).query).get("address",[""])[0]
        if address=="Missing location":route.fulfill(status=200,json={"ok":True,"candidates":[]},headers={"Access-Control-Allow-Origin":"*"});return
        lat,lon=(40.7,-74) if address=="Source city" else (42.36,-71.06)
        route.fulfill(status=200,json={"ok":True,"candidates":[{"label":address,"lat":lat,"lon":lon,"resultType":"city"}]},headers={"Access-Control-Allow-Origin":"*"})
    p.route("**/geocode?*",mock);example(p);setfield(p,"A","endpoint-method","address")
    for end,query in [("source","Source city"),("destination","Destination city")]:
        lookup(p,end,query);p.locator(f'#A-{end}-lookup .candidate').click()
    assert "Selected: Source city" in text(p,"#A-source-lookup");near(total(p,"B"),177.0)
    lookup(p,"destination","Missing location");p.wait_for_function("document.querySelector('#A-destination-lookup').textContent.includes('No matching')")
    p.click('[data-action="coordinates"][data-path="A"]');assert p.locator("#A-endpoint-sourceLat").count()==1

@case("Responsive layouts, unique IDs, labels, and keyboard entry")
def layout(p): responsive(p)

if __name__=="__main__": run()
