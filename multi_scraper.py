import asyncio
from playwright.async_api import async_playwright
import json

async def multi_lookup(phone):
    results = {}
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        
        # Target 1: GetContact web lookup
        try:
            page = await ctx.new_page()
            url = f"https://www.getcontact.com/en/number-lookup?number={phone}"
            await page.goto(url, timeout=20000, wait_until="domcontentloaded")
            await page.wait_for_timeout(5000)
            
            # Scroll to load dynamic content
            for _ in range(3):
                await page.evaluate("window.scrollBy(0, 400)")
                await page.wait_for_timeout(1000)
            
            text = await page.inner_text("body")
            clean = text.encode("ascii", "ignore").decode("ascii")
            
            gc_result = {"status": "scraped", "text_length": len(clean)}
            
            # Look for name patterns
            lines = [l.strip() for l in clean.split("\n") if l.strip()]
            for line in lines:
                if len(line) > 2 and len(line) < 60:
                    if not any(skip in line.lower() for skip in ["cookie", "privacy", "terms", "download", "install", "http", "www.", ".com", "app store", "google play"]):
                        if any(c.isupper() for c in line[:3]):
                            gc_result["name_candidate"] = line
                            break
            
            # Look for spam/risk indicators  
            for line in lines:
                low = line.lower()
                if any(kw in low for kw in ["safe", "risk", "spam", "fraud", "high", "low", "potential"]):
                    gc_result["risk_info"] = line[:200]
                    break
            
            results["getcontact"] = gc_result
            await page.close()
        except Exception as e:
            results["getcontact"] = {"error": str(e)[:200]}
        
        # Target 2: Sync.me
        try:
            page = await ctx.new_page()
            url = f"https://sync.me/search/?number={phone}"
            await page.goto(url, timeout=20000, wait_until="domcontentloaded")
            await page.wait_for_timeout(5000)
            
            text = await page.inner_text("body")
            clean = text.encode("ascii", "ignore").decode("ascii")
            
            sm_result = {"status": "scraped", "text_length": len(clean)}
            lines = [l.strip() for l in clean.split("\n") if l.strip()]
            for line in lines:
                if len(line) > 2 and len(line) < 60:
                    if not any(skip in line.lower() for skip in ["cookie", "privacy", "terms", "download", "install", "http", "www."]):
                        if any(c.isupper() for c in line[:3]):
                            sm_result["name_candidate"] = line
                            break
            
            results["syncme"] = sm_result
            await page.close()
        except Exception as e:
            results["syncme"] = {"error": str(e)[:200]}
        
        # Target 3: Tellows
        try:
            page = await ctx.new_page()
            num_clean = phone.replace("+", "").replace(" ", "")
            url = f"https://www.tellows.id/id/num/{num_clean}"
            await page.goto(url, timeout=20000, wait_until="domcontentloaded")
            await page.wait_for_timeout(3000)
            
            text = await page.inner_text("body")
            clean = text.encode("ascii", "ignore").decode("ascii")
            
            tl_result = {"status": "scraped", "text_length": len(clean)}
            lines = [l.strip() for l in clean.split("\n") if l.strip()]
            for line in lines[:30]:
                if len(line) > 2 and len(line) < 80:
                    tl_result["preview"] = line
                    break
            
            results["tellows"] = tl_result
            await page.close()
        except Exception as e:
            results["tellows"] = {"error": str(e)[:200]}
        
        await browser.close()
    
    return {"phone": phone, "results": results}

if __name__ == "__main__":
    r = asyncio.run(multi_lookup("+6281321351610"))
    print(json.dumps(r, indent=2, ensure_ascii=False))
