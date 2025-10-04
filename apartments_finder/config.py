import json
import os
from typing import Set, Dict, Any

from dotenv import load_dotenv

from apartment_post_filter import ApartmentFilter, PostFilter

load_dotenv("../.env")

with open('../apartments_finder_config.json', encoding='utf-8') as f:
    _apartments_finder_config: Dict[str, Any] = json.load(f)


class Config:
    OPENAI_API_KEY: str = os.environ["OPENAI_API_KEY"]

    TELEGRAM_BOT_API_KEY: str = os.environ["TELEGRAM_BOT_API_KEY"]
    TELEGRAM_BOT_APARTMENTS_GROUP_CHAT_ID: str = os.environ[
        "TELEGRAM_BOT_APARTMENTS_GROUP_CHAT_ID"
    ]
    TELEGRAM_BOT_APARTMENTS_LOGS_GROUP_CHAT_ID: str = os.environ.get(
        "TELEGRAM_BOT_APARTMENTS_LOGS_GROUP_CHAT_ID"
    )

    # BrightData API settings
    BRIGHTDATA_API_TOKEN: str = os.environ["BRIGHTDATA_API_TOKEN"]
    BRIGHTDATA_DATASET_ID: str = os.environ["BRIGHTDATA_DATASET_ID"]  
    
    # Convert Facebook group IDs to full URLs for BrightData
    FACEBOOK_GROUP_URLS: Set[str] = os.environ["FACEBOOK_GROUP_URLS"].split(',')
    
    # BrightData polling settings
    BRIGHTDATA_POLL_INTERVAL: int = 30  # seconds
    BRIGHTDATA_MAX_WAIT_TIME: int = 1800  # 30 minutes

    MAX_TEXT_LEN: int = 800
    MAX_MINUTES_DIFFERENCE: int = 150

    APARTMENT_FILTERS = [ApartmentFilter(**f) for f in _apartments_finder_config['apartment_filters']]
    POST_FILTERS = [PostFilter(**f) for f in _apartments_finder_config['post_filters']]

    MAX_POSTS_TO_ENRICH_IN_RUN = _apartments_finder_config['max_posts_to_enrich_in_run']

    POSTS_PER_GROUP_LIMIT = _apartments_finder_config['posts_per_group_limit']
    TOTAL_POSTS_LIMIT = _apartments_finder_config['total_posts_limit']


config = Config()
