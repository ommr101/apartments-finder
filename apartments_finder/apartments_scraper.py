import json
from abc import ABC, abstractmethod
from datetime import datetime
from typing import AsyncIterator

from browser_use import Agent
from browser_use.llm import ChatOpenAI
from browser_use.controller.service import Controller
from browser_use.browser import BrowserSession
from dateutil.parser import parse
from entities import ApartmentPost
from logger import logger


class ApartmentsScraper(ABC):
    @abstractmethod
    def get_apartments(self) -> AsyncIterator[ApartmentPost]:
        pass


class BrowserUseComScraper(ApartmentsScraper):
    def __init__(self, username, password, group_ids, posts_per_group_limit, total_posts_limit):
        self._total_posts_limit = total_posts_limit

        prompt = self._create_prompt(username, password, group_ids, posts_per_group_limit)                
        
        initial_actions = [
	        {'go_to_url': {'url': 'https://www.facebook.com'}}
        ]
        
        browser_session = BrowserSession(
            browser_type="chrome",
            headless=True
        )
        
        self._agent = Agent(
            task=prompt,
            initial_actions=initial_actions,
            controller=Controller(output_model=ApartmentPost),
            llm=ChatOpenAI(model="gpt-4o"),
            max_steps=50,
            browser_session=browser_session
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
1. If you are already logged in, skip this step, otherwise log in with the username '{username}' and password '{password}'. You will need to find the username and password input fields and the login button.
2. After logging in, iterate through the following list of Facebook group IDs: [{group_ids_str}].
3. For each group ID in the list, navigate to its group page (e.g., https://www.facebook.com/groups/GROUP_ID/?sorting_setting=CHRONOLOGICAL). Overall you will check {len(group_ids)} groups and not more!.
4. Once on a group page, please scrape the {posts_per_group_limit} most recent posts.
5. For each post you find:
  5.1. If there is a see more button, click it  
  5.2. Click the timestamp of the post
  5.3. Extract the following information
    - The full text content of the post.
    - The URL of the post which is the current URL of the browser.
    - The timestamp of the post. If the timestamp is not a standard format, try your best and estimate it according to the post timestamp as it appears. 
6. After scraping the {posts_per_group_limit} posts from each of the {len(group_ids)} groups, please return all the data as a single JSON array. Each element in the array should be an object with the following keys: "post_original_text", "post_url", "post_date".

Example of the expected JSON output:
[
    {{
        "post_original_text": "Post content from group 1.",
        "post_url": "https://www.facebook.com/commerce/listing/736958680962132/?media_id=0&ref=share_attachment",
        "post_date": "2025-08-09T12:30:00"
    }},
    {{
        "post_original_text": "Post content from group 2.",
        "post_url": "https://www.facebook.com/photo/?fbid=131250344113&set=pcb.28213582",
        "post_date": "2025-08-09T11:00:00"
    }}
]

Please make sure the final output is ONLY the JSON data, with no other text before or after it.
"""