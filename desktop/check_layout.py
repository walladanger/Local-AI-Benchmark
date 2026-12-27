from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome')
 t=b.new_page()
 t.on("pageerror",lambda e:print(e))
 t.goto(Path('../preview/index.html').resolve().as_uri())
 t.wait_for_selector('main',timeout=5000)
 for w,h in [(980,780),(1920,1080),(3440,1440)]:
  t.set_viewport_size(dict(width=w,height=h))
  print(w,t.evaluate("""()=>[document.body.scrollWidth,getComputedStyle(document.querySelector('.tiles')).gridTemplateColumns, ...Array.from(document.querySelectorAll('.monitorRail section'),x=>x.offsetHeight)]"""))
 t.locator('[aria-label="Refresh status"]').hover()
 t.wait_for_timeout(850)
 print(t.locator('[role=tooltip]').all_text_contents())
 t.get_by_text('Settings',exact=True).first.click(timeout=2000)
 print(t.locator('.columns>.panel').evaluate_all('xs=>xs.map(x=>x.getBoundingClientRect().bottom)'))
 b.close()
