from scraper import TCDDScraper
from datetime import datetime, timedelta
import asyncio

async def test():
    print("Testing TCDD Scraper with Playwright...")
    
    async with TCDDScraper(headless=True) as scraper:
        test_date = (datetime.now() + timedelta(days=7)).strftime("%d.%m.%Y")
        print(f"\nSearching: Ankara Gar -> İstanbul(Söğütlüçeşme) on {test_date}\n")
        
        results = await scraper.search_route("Ankara Gar", "İstanbul(Söğütlüçeşme)", test_date)
        
        print(f"\n✅ Test completed!")
        print(f"Found {len(results)} available trains")
        
        if results:
            print("\nResults:")
            for i, result in enumerate(results, 1):
                print(f"  {i}. {result}")
        else:
            print("\nNo tickets available for this route and date.")
            print("This is normal if trains are fully booked or not yet released for sale.")

if __name__ == "__main__":
    asyncio.run(test())
