from abc import ABC, abstractmethod
from typing import AsyncIterator, Set, Dict, List, Optional
from datetime import datetime
import random

from brightdata import BrightDataClient

from entities import ApartmentPost
from logger import logger


class ApartmentsScraper(ABC):
    @abstractmethod
    def get_apartments(self) -> AsyncIterator[ApartmentPost]:
        pass


class BrightDataFacebookGroupsScraper(ApartmentsScraper):
    def __init__(self, api_token: str, group_urls: Set[str], posts_per_group_limit: int,
                 total_posts_limit: int, start_date: str = None, end_date: str = None, 
                 lookback_time_minutes: int = None):
        """
        Initialize BrightData Facebook Groups Scraper using the official SDK

        Args:
            api_token: BrightData API authentication token
            group_urls: Set of Facebook group URLs to scrape
            posts_per_group_limit: Maximum posts per group
            total_posts_limit: Maximum total posts across all groups
            start_date: Start date in MM-DD-YYYY format (optional)
            end_date: End date in MM-DD-YYYY format (optional)
            lookback_time_minutes: Maximum age of posts in minutes (optional)
        """
        self.api_token = api_token
        self.group_urls = group_urls
        self.posts_per_group_limit = posts_per_group_limit
        self.total_posts_limit = total_posts_limit
        self.start_date = start_date
        self.end_date = end_date
        self.lookback_time_minutes = lookback_time_minutes

        self.max_wait_time = 1800  # 30 minutes

    async def get_apartments(self) -> AsyncIterator[ApartmentPost]:
        """Main method to get apartments from BrightData API using the SDK"""
        try:
            logger.info(f"Starting BrightData SDK job for {len(self.group_urls)} groups sequentially")
            posts_yielded = 0

            async with BrightDataClient(token=self.api_token) as client:
                urls = list(self.group_urls)
                random.shuffle(urls)

                for url in urls:
                    if posts_yielded >= self.total_posts_limit:
                        logger.info("Total posts limit reached globally. Stopping...")
                        break

                    logger.info(f"Scraping group: {url}")
                    
                    # One request per group URL
                    scrape_result = await client.scrape.facebook.posts_by_group(
                        url=url,
                        num_of_posts=self.posts_per_group_limit,
                        start_date=self.start_date,
                        end_date=self.end_date,
                        timeout=self.max_wait_time
                    )

                    if scrape_result.error:
                        logger.error(f"Error scraping group {url}: {scrape_result.error}")
                        continue
                        
                    if not scrape_result.data or not isinstance(scrape_result.data, list):
                         logger.warning(f"No data returned for group {url}")
                         continue

                    logger.info(f"Received {len(scrape_result.data)} posts for group {url}")
                    
                    for raw_post in scrape_result.data:
                        if posts_yielded >= self.total_posts_limit:
                            logger.info("Total posts limit reached during ingestion. Stopping...")
                            return

                        try:
                            apartment_post = self._parse_brightdata_post(raw_post)
                            yield apartment_post
                            posts_yielded += 1
                        except Exception:
                            logger.exception("Failed to parse post")
                            continue

        except Exception as e:
            logger.error(f"Error in BrightData SDK scraper: {str(e)}")
            raise

    def _parse_brightdata_post(self, raw_post: Dict) -> ApartmentPost:
        """Convert BrightData response to ApartmentPost"""
        
        post_original_text = raw_post.get("content", "")
        post_url = raw_post.get("url", "")
        
        date_str = raw_post.get("date_posted", "")
        post_date = self._parse_date(date_str)
        
        return ApartmentPost(
            post_original_text=post_original_text,
            post_url=post_url,
            post_date=post_date,
            rent=raw_post.get("price", 0),
        )

    def _parse_date(self, date_str: Optional[str]) -> datetime:
        """Parse BrightData ISO date format"""
        try:
            return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        except (ValueError, AttributeError):
            logger.warning(f"Failed to parse date: {date_str}")
            return datetime.now()
