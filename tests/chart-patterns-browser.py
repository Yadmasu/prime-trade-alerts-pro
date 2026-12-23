"""Run from repo root with Playwright, chromium and LWC_JS pointing to 4.2.3 standalone."""
import subprocess,json,os
from pathlib import Path
from playwright.sync_api import sync_playwright
data=json.loads(subprocess.check_output(['node','tests/chart-patterns.test.js','--fixture']))
def serve(route):
    url=route.request.url.split('?')[0]
    if 'lightweight-charts' in url:
        return route.fulfill(path=os.environ['LWC_JS'],content_type='application/javascript')
    if url.startswith('http://localhost/'):
        path=Path(url.split('/')[-1] or 'index.html')
        if path.is_file() and path.suffix in ('.html','.js'):
            return route.fulfill(path=str(path))
    route.abort()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROME','/usr/bin/chromium'),args=['--no-sandbox'])
    for width in (375,1280):
        page=browser.new_page(viewport={'width':width,'height':820},has_touch=width<500)
        page.route('**/*',serve)
        errors=[]
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.goto('http://localhost/')
        page.wait_for_timeout(450)
        page.evaluate("""bars=>{
          window.fixture=bars;
          drawChart(bars,{fastN:9,slowN:21,side:'WAIT'},'TEST','15m');
        }""",data)
        toggle=page.locator('#patternToggle')
        assert toggle.get_attribute('aria-pressed')=='false'
        assert not page.locator('#patternPanel').is_visible()
        page.evaluate("""()=>{window.drawn=[];const orig=CanvasRenderingContext2D.prototype.fillText;
        CanvasRenderingContext2D.prototype.fillText=function(s,...a){if(['C','T?','×','N'].includes(String(s).split(' ')[0]))drawn.push(s.split(' ')[0]);return orig.call(this,s,...a)}}""")
        toggle.click()
        page.wait_for_timeout(250)
        summary=page.locator('#patternSummary')
        print(width,summary.inner_text(),errors)
        assert 'Double Top' in summary.inner_text()
        assert set(page.evaluate('drawn'))=={'N','C','T?','×'}
        assert page.evaluate("patternPanel.scrollWidth<=patternPanel.clientWidth+1")
        page.evaluate("drawn=[];liveChart.timeScale().setVisibleLogicalRange({from:1,to:32})")
        page.wait_for_timeout(150)
        assert 'T?' in page.evaluate('drawn')
        for lang,word in [('am','ጥናት'),('ti','መጽናዕቲ'),('en','Research')]:
            page.evaluate("lang=>{uiLang.value=lang;uiLang.dispatchEvent(new Event('change',{bubbles:true}))}",lang)
            assert word in summary.inner_text()
        page.locator('#patternPanel summary').click()
        page.locator('#patternOptions input[value="Double Top"]').uncheck()
        assert 'No valid' in summary.inner_text()
        page.locator('#patternOptions input[value="Double Top"]').check()
        page.evaluate("drawChart(fixture.map(b=>({...b,h:100,l:100,c:100,o:100})),{fastN:9,slowN:21,side:'WAIT'},'OTHER','1h')")
        assert 'No valid' in summary.inner_text()
        page.evaluate("drawChart(fixture,{fastN:9,slowN:21,side:'WAIT'},'TEST','15m')")
        assert 'Double Top' in summary.inner_text()
        page.wait_for_timeout(250)
        page.evaluate("drawn=[]")
        toggle.click()
        page.wait_for_timeout(150)
        assert not page.evaluate('drawn') and not errors,errors
        page.close()
    browser.close()
