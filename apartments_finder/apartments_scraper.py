from abc import ABC, abstractmethod
from typing import AsyncIterator, Set, List, Dict
from datetime import datetime

import asyncio
from aiohttp import ClientTimeout
from aiohttp_retry import RetryClient, ExponentialRetry

from entities import ApartmentPost
from logger import logger


class ApartmentsScraper(ABC):
    @abstractmethod
    def get_apartments(self) -> AsyncIterator[ApartmentPost]:
        pass

class BrightDataFacebookGroupsScraper(ApartmentsScraper):
    def __init__(self, api_token: str, group_urls: Set[str], posts_per_group_limit: int, 
                 total_posts_limit: int, dataset_id: str = "gd_lz11l67o2cb3r0lkj3",
                 start_date: str = None, end_date: str = None, lookback_time_minutes: int = None):
        """
        Initialize BrightData Facebook Groups Scraper
        
        Args:
            api_token: BrightData API authentication token
            group_urls: Set of Facebook group URLs to scrape
            posts_per_group_limit: Maximum posts per group
            total_posts_limit: Maximum total posts across all groups
            dataset_id: BrightData dataset ID (default from your example)
            start_date: Start date in MM-DD-YYYY format (optional)
            end_date: End date in MM-DD-YYYY format (optional)
            lookback_time_minutes: Maximum age of posts in minutes (optional)
        """
        self.api_token = api_token
        self.group_urls = group_urls
        self.posts_per_group_limit = posts_per_group_limit
        self.total_posts_limit = total_posts_limit
        self.dataset_id = dataset_id
        self.start_date = start_date
        self.end_date = end_date
        self.lookback_time_minutes = lookback_time_minutes
        
        self.base_url = "https://api.brightdata.com/datasets/v3/"
        self.poll_interval = 30  # seconds
        self.max_wait_time = 1800  # 30 minutes
        self.fetch_retry_interval = 30  # seconds between retries for building status
        self.max_fetch_retries = 10  # maximum number of retries for building status
        
        # Create session with default headers and base URL
        self._default_headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json"
        }
        self.session = RetryClient(
            base_url=self.base_url,
            headers=self._default_headers,
            timeout=ClientTimeout(total=15),
            retry_options=ExponentialRetry(attempts=5, statuses={502})
        )

    async def get_apartments(self) -> AsyncIterator[ApartmentPost]:
        """Main method to get apartments from BrightData API"""
        try:    
            # # Step 1: Create batch request for all groups
            # batch_payload = self._create_batch_payload()
            # logger.info(f"Starting BrightData batch job for {len(batch_payload)} groups")
            
            # # Step 2: Initiate the collection job
            # snapshot_id = await self._start_batch_collection_job(batch_payload)
            # logger.info(f"BrightData job started with snapshot_id: {snapshot_id}")
            
            # # Step 3: Poll until job completion
            # await self._wait_for_job_completion(snapshot_id)
            # logger.info(f"BrightData job completed for snapshot_id: {snapshot_id}")
            
            # Step 4: Fetch and yield results
            async for apartment_post in self._fetch_batch_results("sd_mkojwm97lysnvuipf"):
                yield apartment_post
                
        except Exception as e:
            logger.error(f"Error in BrightData scraper: {str(e)}")
            raise
        finally:
            # Clean up session
            await self._cleanup_session()

    def _create_batch_payload(self) -> List[Dict]:
        """Create batch payload for all group URLs"""
        batch_payload = []
        
        for group_url in self.group_urls:
            payload = {
                "url": group_url,
                "num_of_posts": self.posts_per_group_limit
            }
            
            if self.start_date:
                payload["start_date"] = self.start_date
                    
            if self.end_date:
                payload["end_date"] = self.end_date
                
            batch_payload.append(payload)
            
        return batch_payload

    async def _cleanup_session(self) -> None:
        """Clean up and close the session"""
        if self.session and not self.session._closed:
            await self.session.close()
            self.session = None

    async def _start_batch_collection_job(self, batch_payload: List[Dict]) -> str:
        """Start the collection job and return snapshot_id"""
        params = {
            "dataset_id": self.dataset_id,
            "include_errors": "true"
        }
        
        async with self.session.post("trigger", params=params, json=batch_payload) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(f"Failed to start BrightData job: {response.status} - {error_text}")
            
            result = await response.json()
            snapshot_id = result.get("snapshot_id")
            
            if not snapshot_id:
                raise Exception(f"No snapshot_id returned from BrightData: {result}")
                
            return snapshot_id

    async def _wait_for_job_completion(self, snapshot_id: str) -> None:
        """Poll job status until completion"""
        start_time = asyncio.get_event_loop().time()
        
        while True:
            # Check timeout
            if asyncio.get_event_loop().time() - start_time > self.max_wait_time:
                raise Exception(f"BrightData job timed out after {self.max_wait_time} seconds")
            
            async with self.session.get(f"progress/{snapshot_id}") as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(f"Failed to check job status: {response.status} - {error_text}")
                
                result = await response.json()
                status = result.get("status")
                
                logger.info(f"BrightData job status: {status}")
                
                if status == "ready":
                    return
                elif status == "failed":
                    raise Exception(f"BrightData job failed: {result}")
                elif status in ["running", "pending"]:
                    # Continue polling
                    await asyncio.sleep(self.poll_interval)
                else:
                    logger.warning(f"Unknown job status: {status}")
                    await asyncio.sleep(self.poll_interval)

    async def _fetch_batch_results(self, snapshot_id: str) -> AsyncIterator[ApartmentPost]:
        """Fetch results and convert to ApartmentPost objects"""
        params = {"format": "json"}
        retry_count = 0
        
        while retry_count <= self.max_fetch_retries:
            logger.info(f"Fetching results for snapshot_id: {snapshot_id}")
            async with self.session.get(f"snapshot/{snapshot_id}", params=params) as response:
                logger.info(f"Response status: {response.status}")
                if not (200 <= response.status < 300):
                    error_text = await response.text()
                    raise Exception(f"Failed to fetch results: {response.status} - {error_text}")
                
                results = await response.json()
                
                # Check if results indicate "building" status
                if isinstance(results, dict) and results.get("status") == "building":
                    if retry_count >= self.max_fetch_retries:
                        raise Exception(f"Results still building after {self.max_fetch_retries} retries. Giving up.")
                    
                    retry_count += 1
                    message = results.get("message", "Snapshot is building")
                    logger.info(f"{message}. Retry {retry_count}/{self.max_fetch_retries}. Waiting {self.fetch_retry_interval} seconds...")
                    await asyncio.sleep(self.fetch_retry_interval)
                    continue
        
                
                # If we get here, results should be a list
                logger.info(f"Retrieved {len(results)} posts from BrightData")
                
                posts_yielded = 0
                for raw_post in results:
                    if posts_yielded >= self.total_posts_limit:
                        logger.info("Total posts limit reached. Stopping...")
                        break
                    
                    try:
                        apartment_post = self._parse_brightdata_post(raw_post)                    
                        
                        yield apartment_post
                        posts_yielded += 1
                        
                        logger.info(f"Processed post {posts_yielded}/{min(len(results), self.total_posts_limit)}")
                        
                    except Exception:
                        logger.exception(f"Failed to parse post")
                        continue
                
                # Successfully processed results, break out of retry loop
                break

    def _parse_brightdata_post(self, raw_post: Dict) -> ApartmentPost:
        """Convert BrightData response to ApartmentPost"""
        
        # Required fields
        post_original_text = raw_post.get("content", "")
        post_url = raw_post.get("url", "")
        
        # Parse date - BrightData returns ISO format: "2025-09-09T15:33:13.000Z"
        date_str = raw_post.get("date_posted", "")
        post_date = self._parse_date(date_str)
        
        # Log additional info for debugging
        group_name = raw_post.get("group_name", "Unknown")
        author = raw_post.get("user_username_raw", "Unknown")
        logger.info(f"Found post from group: {group_name}, by: {author}")
        
        # Log extracted data if available
        if raw_post.get("price"):
            logger.info(f"Extracted price: {raw_post['price']}")
        if raw_post.get("location"):
            logger.info(f"Extracted location: {raw_post['location']}")
        
        return ApartmentPost(
            post_original_text=post_original_text,
            post_url=post_url,
            post_date=post_date,
            rent=raw_post.get("price", 0),
        )

    def _parse_date(self, date_str: str) -> datetime:
        """Parse BrightData ISO date format"""
        try:
            # "2025-09-09T15:33:13.000Z" → datetime object
            return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        except (ValueError, AttributeError):
            logger.warning(f"Failed to parse date: {date_str}")
            return datetime.now()  # Fallback to current time
