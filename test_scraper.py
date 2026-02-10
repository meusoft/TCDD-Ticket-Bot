from scraper import TCDDScraper
from datetime import datetime, timedelta
import asyncio


async def test_with_debug():
    """Test scraper with visible browser and debug info"""
    print("Testing TCDD Scraper with debug mode...")
    
    scraper = TCDDScraper(headless=False)
    await scraper.start()
    try:
        print("Navigating to TCDD...")
        await scraper.page.goto("https://ebilet.tcddtasimacilik.gov.tr/", timeout=60000)
        print("Page loaded. Waiting for user to manually check...")
        print("You have 60 seconds to inspect the page.")
        await asyncio.sleep(60)
        print("Debug session ended.")
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await scraper.close()


async def test_route():
    """Test a specific route"""
    print("Testing specific route...")
    
    async with TCDDScraper(headless=False) as scraper:
        test_date = "24.01.2026"
        print(f"Searching for: Ankara Gar -> İstanbul(Söğütlüçeşme) on {test_date}")
        
        results = await scraper.search_route("Ankara Gar", "İstanbul(Söğütlüçeşme)", test_date)
        
        print(f"\n=== RESULTS ({len(results)} found) ===")
        for i, result in enumerate(results, 1):
            print(f"{i}. {result}")


async def test_tomorrow():
    """Test with tomorrow's date"""
    print("Testing with tomorrow's date...")
    
    async with TCDDScraper(headless=False) as scraper:
        test_date = (datetime.now() + timedelta(days=1)).strftime("%d.%m.%Y")
        print(f"Date: {test_date}")
        
        results = await scraper.search_route("Eskişehir", "Ankara Gar", test_date)
        
        print(f"\n=== RESULTS ({len(results)} found) ===")
        for i, result in enumerate(results, 1):
            print(f"{i}. {result}")


if __name__ == "__main__":
    import sys
    
    async def run_tests():
        if len(sys.argv) > 1:
            if sys.argv[1] == "debug":
                await test_with_debug()
            elif sys.argv[1] == "route":
                await test_route()
            elif sys.argv[1] == "tomorrow":
                await test_tomorrow()
        else:
            print("Usage: python test_scraper.py [debug|route|tomorrow]")
            print("  debug    - Open browser for manual inspection")
            print("  route    - Test specific route with visible browser")
            print("  tomorrow - Test with tomorrow's date")
    
    asyncio.run(run_tests())
