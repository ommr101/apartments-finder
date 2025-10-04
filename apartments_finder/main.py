import asyncio
from datetime import datetime, timedelta
import pytz

import telegram

from apartment_post_enricher import (ApartmentPostEnricher)
from apartment_post_filter import (ApartmentPostFilterer)
from apartments_scraper import BrightDataFacebookGroupsScraper, ApartmentsScraper
from config import config
from exceptions import EnrichApartmentPostError
from logger import logger


async def main():
    bot = telegram.Bot(config.TELEGRAM_BOT_API_KEY)

    apartment_scraper: ApartmentsScraper = BrightDataFacebookGroupsScraper(
        api_token=config.BRIGHTDATA_API_TOKEN,
        group_urls=config.FACEBOOK_GROUP_URLS,
        posts_per_group_limit=config.POSTS_PER_GROUP_LIMIT,
        total_posts_limit=config.TOTAL_POSTS_LIMIT,
        dataset_id=config.BRIGHTDATA_DATASET_ID,
        # Filter posts from yesterday only
        start_date=(datetime.now() - timedelta(days=1)).strftime("%m-%d-%Y"),
        end_date=datetime.now().strftime("%m-%d-%Y"),
        lookback_time_minutes=600
    )

    apartment_post_parser = ApartmentPostEnricher()

    apartment_post_filterer = ApartmentPostFilterer()

    enriched_posts = 0

    try:
        apartment_posts_iter = apartment_scraper.get_apartments()

        async for apartment_post in apartment_posts_iter:
            if enriched_posts >= config.MAX_POSTS_TO_ENRICH_IN_RUN:
                logger.info("Enriched posts limit had been exceeded. Stopping run...")
                break

            if await apartment_post_filterer.should_ignore_post(apartment_post, config.POST_FILTERS):
                logger.info("Post should be ignored. Skipping it...")
                continue

            try:
                apartment_post = await apartment_post_parser.enrich(apartment_post)
                enriched_posts += 1

                logger.info("Successfully enriched this apartment with more data")
            except EnrichApartmentPostError:
                logger.info("Could not enrich data from post. Skipping post...")
                continue

            if not await apartment_post_filterer.is_match(apartment_post, config.APARTMENT_FILTERS):
                logger.info("Apartment post did not match any filter. Skipping it")
                continue

            logger.info("Successfully matched this apartment with one of the filters")

            apartment_post_text = await apartment_post.to_telegram_msg()
            await bot.send_message(
                text=apartment_post_text,
                chat_id=config.TELEGRAM_BOT_APARTMENTS_GROUP_CHAT_ID,
            )

            logger.info("Successfully sent this apartment to the telegram bot")

    except Exception:  # pylint: disable=W0718
        logger.exception("Unexpected error - stopping execution...")

    if config.TELEGRAM_BOT_APARTMENTS_LOGS_GROUP_CHAT_ID:
        with open("../app.log", 'rb') as f:
            await bot.send_document(
                chat_id=config.TELEGRAM_BOT_APARTMENTS_LOGS_GROUP_CHAT_ID,
                document=f
            )


async def scheduler():
    """Run the main function every 3 hours continuously, but only between 09:00-23:00 Israel time."""
    israel_tz = pytz.timezone('Asia/Jerusalem')
    logger.info("Starting apartment finder scheduler - will run every 3 hours between 09:00-23:00 Israel time")
    
    def is_within_operating_hours():
        """Check if current time is between 09:00 and 23:00 Israel time."""
        now_israel = datetime.now(israel_tz)
        current_hour = now_israel.hour
        return 9 <= current_hour < 23
    
    def get_next_valid_time():
        """Calculate when the next valid operating window starts."""
        now_israel = datetime.now(israel_tz)
        current_hour = now_israel.hour
        
        if current_hour < 9:
            # Before 09:00 - wait until 09:00 today
            next_run = now_israel.replace(hour=9, minute=0, second=0, microsecond=0)
        else:
            # After 23:00 - wait until 09:00 tomorrow
            next_run = (now_israel + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        
        return next_run
    
    def seconds_until_next_valid_time():
        """Calculate seconds to wait until next valid operating window."""
        next_valid = get_next_valid_time()
        now_israel = datetime.now(israel_tz)
        return (next_valid - now_israel).total_seconds()
    
    while True:
        try:
            # Check if we're within operating hours
            if not is_within_operating_hours():
                wait_seconds = seconds_until_next_valid_time()
                next_valid_time = get_next_valid_time()
                logger.info(f"Outside operating hours (09:00-23:00 Israel time). Waiting until {next_valid_time.strftime('%Y-%m-%d %H:%M:%S %Z')} ({wait_seconds/3600:.1f} hours)")
                await asyncio.sleep(wait_seconds)
                continue
            
            logger.info("Starting apartment finder run...")
            start_time = datetime.now()
            
            await main()
            
            end_time = datetime.now()
            duration = end_time - start_time
            logger.info(f"Apartment finder run completed in {duration.total_seconds():.2f} seconds")
            
        except Exception as e:
            logger.exception(f"Error in scheduler: {e}")
        
        # Wait 3 hours, but check if we'll still be in operating hours
        logger.info("Waiting 3 hours until next run...")
        await asyncio.sleep(3 * 60 * 60)


if __name__ == "__main__":
    # Run the scheduler instead of just main()
    asyncio.run(scheduler())
