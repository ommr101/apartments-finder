import asyncio
import json
import random
from abc import ABC, abstractmethod
from datetime import datetime
from typing import AsyncIterator

from browser_use import Agent
from browser_use.llm import ChatOpenAI
from dateutil.parser import parse
from entities import ApartmentPost
from apartments_finder.logger import logger


class ApartmentsScraper(ABC):
    @abstractmethod
    def get_apartments(self) -> AsyncIterator[ApartmentPost]:
        pass


class BrowserUseComScraper(ApartmentsScraper):
    def __init__(self, username, password, group_ids, posts_per_group_limit, total_posts_limit):
        self._total_posts_limit = total_posts_limit

        prompt = self._create_prompt(username, password, group_ids, posts_per_group_limit)
        self._agent = Agent(
            task=prompt,
            llm=ChatOpenAI(model="gpt-4o"),
        )

    async def get_apartments(self) -> AsyncIterator[ApartmentPost]:
        logger.info("Starting browser-use.com agent to scrape all groups in one session.")
        result = await self._agent.run()
        total_posts_counter = 0

        try:
            posts_data = json.loads(result)
            for post_data in posts_data:
                date_str = post_data.get("date")
                try:
                    post_date = parse(date_str)
                except (ValueError, TypeError):
                    logger.warning(f"Could not parse date string: {date_str}. Using current time as fallback.")
                    post_date = datetime.now()

                apartment_post = ApartmentPost(
                    post_original_text=post_data.get("text"),
                    post_url=post_data.get("url"),
                    post_date=post_date,
                )
                yield apartment_post

                total_posts_counter += 1
                if total_posts_counter >= self._total_posts_limit:
                    logger.info("Total posts limit reached. Stop returning more posts...")
                    return

        except (json.JSONDecodeError, TypeError) as e:
            logger.error(f"Failed to parse agent response: {e}")
            logger.error(f"Agent response: {result}")

    @staticmethod
    def _create_prompt(username, password, group_ids, posts_per_group_limit) -> str:
        group_ids_str = ", ".join(f'"{g}"' for g in group_ids)
        return f"""
Please perform the following task in a single browser session:
1. Go to https://www.facebook.com.
2. Log in with the username '{username}' and password '{password}'. You will need to find the username and password input fields and the login button.
3. After logging in, iterate through the following list of Facebook group IDs: [{group_ids_str}].
4. For each group ID in the list, navigate to its group page (e.g., https://www.facebook.com/groups/GROUP_ID).
5. Once on a group page, please scrape the {posts_per_group_limit} most recent posts.
6. For each post you find, extract the following information:
    - The full text content of the post.
    - The direct URL to the post.
    - The date and time the post was published.

7. After scraping all the posts from all the groups, please return all the data as a single JSON array. Each element in the array should be an object with the following keys: "text", "url", "date".

Example of the expected JSON output:
[
    {{
        "text": "Post content from group 1.",
        "url": "https://www.facebook.com/groups/group1/posts/123/",
        "date": "2025-08-09T12:30:00"
    }},
    {{
        "text": "Post content from group 2.",
        "url": "https://www.facebook.com/groups/group2/posts/456/",
        "date": "2025-08-09T11:00:00"
    }}
]

Please make sure the final output is ONLY the JSON data, with no other text before or after it.
"""
