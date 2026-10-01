import asyncio
from playwright.async_api import async_playwright
import json
import re

async def scrape_truecaller(phone):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        page = await ctx.new_page()
        
        result = {"phone": phone, "source": "truecaller_scraper_v2"}
        
        try:
            url = f"https://www.truecaller.com/search/in/{phone}"
            await page.goto(url, timeout=30000, wait_until="networkidle")
            await page.wait_for_timeout(3000)
            
            # Auto-scroll to trigger lazy loading
            for _ in range(3):
                await page.evaluate("window.scrollBy(0, 500)")
                await page.wait_for_timeout(1000)
            
            # Try to extract name
            name_selectors = [
                '[data-testid="name"]', '.profile-name', 'h1', 
                '.result-name', '[class*="name"]', '[class*="Name"]'
            ]
            for sel in name_selectors:
                try:
                    el = await page.query_selector(sel)
                    if el:
                        text = await el.inner_text()
                        if text and len(text.strip()) > 1:
                            result["name"] = text.strip()
                            break
                except:
                    pass
            
            # Try to extract location
            loc_selectors = [
                '[data-testid="location"]', '.profile-location',
                '[class*="location"]', '[class*="Location"]', '[class*="city"]'
            ]
            for sel in loc_selectors:
                try:
                    el = await page.query_selector(sel)
                    if el:
                        text = await el.inner_text()
                        if text and len(text.strip()) > 1:
                            result["location"] = text.strip()
                            break
                except:
                    pass
            
            # Try spam score
            spam_selectors = [
                '[data-testid="spam-score"]', '[class*="spam"]',
                '[class*="Spam"]', '[class*="risk"]'
            ]
            for sel in spam_selectors:
                try:
                    el = await page.query_selector(sel)
                    if el:
                        text = await el.inner_text()
                        if text:
                            result["spam_info"] = text.strip()[:200]
                            break
                except:
                    pass
            
            # Fallback: get all visible text and search patterns
            body_text = await page.inner_text("body")
            clean = body_text.encode("ascii", "ignore").decode("ascii")
            
            # Search for common patterns in page text
            if "name" not in result:
                # Look for name-like patterns near the phone number
                lines = clean.split("\n")
                for i, line in enumerate(lines):
                    line = line.strip()
                    if line and 2 < len(line) < 50 and not line.startswith(("http", "+", "Sign", "Down", "Prem", "Comm", "Scan")):
                        if any(c.isupper() for c in line) and not line[0].isdigit():
                            result["name_candidate"] = line
                            break
            
            result["page_length"] = len(clean)
            result["status"] = "success"
            
        except Exception as e:
            result["error"] = str(e)[:300]
            result["status"] = "failed"
        finally:
            await browser.close()
        
        return result

if __name__ == "__main__":
    r = asyncio.run(scrape_truecaller("+6281321351610"))
    print(json.dumps(r, indent=2))
