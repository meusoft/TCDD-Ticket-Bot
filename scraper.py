import logging
import json
import re
import asyncio
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from playwright.async_api import async_playwright, Page, Browser, TimeoutError as PlaywrightTimeout

logger = logging.getLogger(__name__)

# Constants
TCDD_URL = "https://ebilet.tcddtasimacilik.gov.tr/"
STATIONS_FILE = "stations.json"
DEFAULT_TIMEOUT = 30000
SEARCH_RESULTS_TIMEOUT = 10000
MAX_TRIPS_TO_CHECK = 10


class TCDDScraper:
    """
    TCDD Train Ticket Scraper using Playwright
    Modern, fast, and reliable browser automation
    """

    def __init__(self, headless: bool = True):
        self.headless = headless
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self.playwright = None
        self._stations: Optional[Dict[str, int]] = None

    async def __aenter__(self):
        """Async context manager entry"""
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.close()

    async def start(self):
        """Initialize browser"""
        try:
            self.playwright = await async_playwright().start()

            self.browser = await self.playwright.chromium.launch(
                headless=self.headless,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                    "--disable-software-rasterizer",
                    "--disable-extensions",
                    "--disable-background-timer-throttling",
                    "--disable-backgrounding-occluded-windows",
                    "--disable-renderer-backgrounding",
                ],
            )

            context = await self.browser.new_context(
                viewport={"width": 1920, "height": 1080},
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            )

            self.page = await context.new_page()
            await self.page.route("**/*", self._block_resources)

            logger.info("Browser started successfully")

        except Exception as e:
            logger.error(f"Failed to start browser: {e}")
            raise

    async def _block_resources(self, route):
        """Block unnecessary resources to speed up loading"""
        resource_type = route.request.resource_type
        if resource_type in ("image", "media", "font"):
            await route.abort()
        else:
            await route.continue_()

    async def close(self):
        """Close browser and cleanup"""
        try:
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
            logger.info("Browser closed")
        except Exception as e:
            logger.error(f"Error closing browser: {e}")

    def _load_stations(self) -> Dict[str, int]:
        """Load station list from JSON file"""
        if self._stations is not None:
            return self._stations

        try:
            with open(STATIONS_FILE, "r", encoding="utf-8") as f:
                stations = json.load(f)
                if isinstance(stations, dict):
                    self._stations = stations
                elif isinstance(stations, list):
                    self._stations = {
                        s["name"]: s["id"]
                        for s in stations
                        if "name" in s and "id" in s
                    }
                else:
                    self._stations = {}
        except Exception as e:
            logger.error(f"Failed to load stations: {e}")
            self._stations = {}

        return self._stations

    def _find_station(self, station_name: str) -> Tuple[Optional[int], Optional[str]]:
        """Find station ID by name (exact match required)"""
        stations = self._load_stations()
        station_name_upper = station_name.upper()

        # Exact match only (no partial matching to avoid false positives)
        for name, station_id in stations.items():
            if name.upper() == station_name_upper:
                return station_id, name

        return None, None

    async def search_route(
        self, from_station: str, to_station: str, date: str
    ) -> List[str]:
        """
        Search for train tickets

        Args:
            from_station: Departure station name
            to_station: Arrival station name
            date: Date in DD.MM.YYYY format

        Returns:
            List of available trains as formatted strings
        """
        if not self.page:
            await self.start()

        try:
            logger.info("Navigating to TCDD website...")
            await self.page.goto(
                TCDD_URL, wait_until="domcontentloaded", timeout=DEFAULT_TIMEOUT
            )

            await self.page.wait_for_load_state("networkidle")
            await self._close_modals()

            # Validate and find stations
            from_id, from_name = self._find_station(from_station)
            if not from_id:
                logger.error(f"Station not found: {from_station}")
                return []

            to_id, to_name = self._find_station(to_station)
            if not to_id:
                logger.error(f"Station not found: {to_station}")
                return []

            logger.info(f"Setting departure station: {from_station} (ID: {from_id})")
            if not await self._set_station("from", from_station):
                return []

            logger.info(f"Setting arrival station: {to_station} (ID: {to_id})")
            if not await self._set_station("to", to_station):
                return []

            logger.info(f"Setting date: {date}")
            if not await self._set_date(date):
                logger.warning("Failed to set date, will try to proceed")

            logger.info("Clicking search button...")
            await self._click_search()

            logger.info("Waiting for results...")
            await asyncio.sleep(3)

            return await self._parse_results()

        except Exception as e:
            logger.error(f"Search failed: {e}", exc_info=True)

            try:
                screenshot_path = (
                    f"error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                )
                await self.page.screenshot(path=screenshot_path)
                logger.info(f"Screenshot saved: {screenshot_path}")
            except Exception:
                pass

            return []

    async def _close_modals(self):
        """Close any modals, cookie banners, or overlays"""
        try:
            close_selectors = [
                "button[class*='close']",
                "button[data-dismiss='modal']",
                ".cookie-banner button",
                ".modal .btn-close",
                "[aria-label='Close']",
            ]

            for selector in close_selectors:
                try:
                    close_btn = await self.page.query_selector(selector)
                    if close_btn:
                        await close_btn.click(timeout=1000)
                        await asyncio.sleep(0.3)
                except Exception:
                    pass

            await self.page.keyboard.press("Escape")
            await asyncio.sleep(0.2)

        except Exception as e:
            logger.debug(f"Error closing modals: {e}")

    async def _set_station(self, direction: str, station_name: str) -> bool:
        """Set departure or arrival station"""
        try:
            if direction == "from":
                input_id = "fromTrainInput"
                container_selector = ".whereFromDropdown"
            else:
                input_id = "toTrainInput"
                container_selector = ".toWhereDropdown"

            await self.page.wait_for_selector(f"#{input_id}", state="visible", timeout=5000)

            await self.page.click(f"#{input_id}")
            await asyncio.sleep(0.5)

            await self.page.fill(f"#{input_id}", station_name)
            await asyncio.sleep(2)

            dropdown_items = await self.page.query_selector_all(".dropdown-item.station")

            if dropdown_items:
                for item in dropdown_items:
                    text = await item.inner_text()
                    if station_name.upper() in text.upper():
                        await item.click()
                        logger.info(f"Selected station: {station_name}")
                        await asyncio.sleep(1)
                        return True

            await self.page.keyboard.press("Enter")
            await asyncio.sleep(0.5)
            return True

        except Exception as e:
            logger.error(f"Error setting station: {e}")
            return False

    async def _set_date(self, date: str) -> bool:
        """Set the travel date"""
        try:
            day, month, year = date.split(".")

            await self.page.click(".departureDate")
            await asyncio.sleep(0.5)

            day_selector = f"text={int(day)}"

            try:
                await self.page.click(day_selector, timeout=2000)
                logger.info(f"Selected date: {date}")
                await asyncio.sleep(0.3)
                return True
            except Exception as e:
                logger.debug(f"Could not click day directly: {e}")

            try:
                await self.page.click("td:has-text('" + str(int(day)) + "')", timeout=2000)
                logger.info(f"Selected date using alternative selector: {date}")
                await asyncio.sleep(0.3)
                return True
            except Exception:
                pass

            return False

        except Exception as e:
            logger.error(f"Error setting date: {e}")
            return False

    async def _click_search(self):
        """Click the search button"""
        try:
            await self.page.wait_for_selector(
                "#searchSeferButton", state="visible", timeout=5000
            )
            await self.page.click("#searchSeferButton", force=True)
            logger.info("Search button clicked")

        except Exception as e:
            logger.warning(f"Regular click failed: {e}, trying JavaScript...")
            await self.page.evaluate(
                """
                const btn = document.querySelector('#searchSeferButton') || 
                           document.querySelector('.btnSeferSearch');
                if (btn) {
                    btn.click();
                    btn.dispatchEvent(new Event('click', { bubbles: true }));
                }
            """
            )
            logger.info("Search button clicked via JavaScript")

    async def _parse_results(self) -> List[str]:
        """Parse search results"""
        results = []

        try:
            await self.page.wait_for_selector(
                "button[id^='gidis']", timeout=SEARCH_RESULTS_TIMEOUT
            )

            trip_buttons = await self.page.query_selector_all("button[id^='gidis']")
            logger.info(f"Found {len(trip_buttons)} trip buttons")

            for i, button in enumerate(trip_buttons[:MAX_TRIPS_TO_CHECK]):
                try:
                    button_text = await button.inner_text()
                    logger.info(f"Processing trip {i}: {button_text[:80]}")

                    if "ANAHAT" in button_text.upper():
                        logger.info(f"Skipping ANAHAT trip {i}")
                        continue

                    logger.info(f"Clicking trip {i}...")
                    await button.click()
                    await asyncio.sleep(1.5)

                    logger.info(f"Checking availability for trip {i}...")
                    has_seats = await self._check_availability()
                    logger.info(f"Trip {i} has seats: {has_seats}")

                    if has_seats:
                        clean_text = button_text.replace("\n", " ").strip()[:100]
                        results.append(f"🚂 {clean_text}")
                        logger.info(f"✅ Added trip {i} to results")
                    else:
                        logger.info(f"❌ Trip {i} has no available seats")

                except Exception as e:
                    logger.warning(f"Error processing trip {i}: {e}")
                    continue

            logger.info(f"Total available trips found: {len(results)}")
            return results

        except PlaywrightTimeout:
            logger.warning("No results found (timeout)")
            return []
        except Exception as e:
            logger.error(f"Error parsing results: {e}")
            return []

    async def _check_availability(self) -> bool:
        """Check if there are available seats in expanded trip"""
        try:
            wagon_buttons = await self.page.query_selector_all("button.btnTicketType")
            logger.info(f"Found {len(wagon_buttons)} ticket type buttons")

            for i, button in enumerate(wagon_buttons):
                try:
                    button_text = await button.inner_text()
                    logger.debug(f"Wagon {i}: {button_text.strip()[:60]}")

                    if any(
                        keyword in button_text.upper()
                        for keyword in ["TEKERLEKLİ", "ENGELLİ", "SANDALYE"]
                    ):
                        logger.debug(f"Wagon {i}: Skipped (wheelchair)")
                        continue

                    if any(
                        keyword in button_text for keyword in ["(", "boş", "müsait"]
                    ):
                        logger.info(f"✅ Wagon {i}: Has available seats - '{button_text.strip()[:40]}'")
                        return True

                    is_disabled = await button.is_disabled()
                    if not is_disabled and "DOLU" not in button_text.upper():
                        logger.info(f"✅ Wagon {i}: Available (not disabled, not full) - '{button_text.strip()[:40]}'")
                        return True

                except Exception as e:
                    logger.warning(f"Error checking wagon {i}: {e}")
                    continue

            logger.info("❌ No available seats found")
            return False

        except Exception as e:
            logger.warning(f"Error checking availability: {e}")
            return False

    def search_route_sync(self, from_station: str, to_station: str, date: str) -> List[str]:
        """Synchronous wrapper for search_route"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(
                self.search_route(from_station, to_station, date)
            )
        finally:
            loop.close()

    @classmethod
    def close_driver(cls):
        """Dummy method for compatibility"""
        pass


# For direct testing
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    async def test():
        async with TCDDScraper(headless=False) as scraper:
            from datetime import timedelta

            test_date = (datetime.now() + timedelta(days=7)).strftime("%d.%m.%Y")

            print(f"\nSearching: Ankara Gar -> İstanbul(Söğütlüçeşme) on {test_date}\n")

            results = await scraper.search_route(
                "Ankara Gar", "İstanbul(Söğütlüçeşme)", test_date
            )

            if results:
                print(f"\n✅ Found {len(results)} available trains:")
                for result in results:
                    print(f"  {result}")
            else:
                print("\n❌ No available trains found")

    asyncio.run(test())
