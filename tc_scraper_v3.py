import asyncio
from playwright.async_api import async_playwright
import json

async def scrape_truecaller_v3(phone):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await ctx.new_page()
        
        result = {"phone": phone, "source": "truecaller_v3_api"}
        
        try:
            # Method 1: Try Truecaller internal search API directly
            api_url = f"https://search5-noneu.truecaller.com/v2/search?countryCode=in&q={phone.replace('+','')}&type=4&encoding=json"
            
            response = await page.goto(api_url, timeout=15000)
            if response and response.status == 200:
                body = await response.text()
                try:
                    data = json.loads(body)
                    result["api_response"] = data
                    result["method"] = "direct_api"
                except:
                    result["raw_response"] = body[:500]
            else:
                result["api_status"] = response.status if response else "no_response"
            
            # Method 2: Try alternative endpoint
            api_url2 = f"https://search5-noneu.truecaller.com/v2/search?countryCode=id&q=6281321351610&type=4&encoding=json"
            response2 = await page.goto(api_url2, timeout=15000)
            if response2 and response2.status == 200:
                body2 = await response2.text()
                try:
                    data2 = json.loads(body2)
                    result["api_response_id"] = data2
                except:
                    result["raw_response_id"] = body2[:500]
            else:
                result["api_status_id"] = response2.status if response2 else "no_response"
                
            result["status"] = "success"
            
        except Exception as e:
            result["error"] = str(e)[:300]
            result["status"] = "failed"
        finally:
            await browser.close()
        
        return result

if __name__ == "__main__":
    r = asyncio.run(scrape_truecaller_v3("+6281321351610"))
    print(json.dumps(r, indent=2, ensure_ascii=False))
