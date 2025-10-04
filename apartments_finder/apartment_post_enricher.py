import asyncio
import datetime
import json

import openai
from pydantic import BaseModel, Field
from config import config

from entities import ApartmentPost
from exceptions import EnrichApartmentPostError
from logger import logger

openai.api_key = config.OPENAI_API_KEY


class ApartmentData(BaseModel):
    rooms: float = Field(description="The number of rooms, e.g. 3.5")
    location: str = Field(description="The location of the apartment, e.g. Tel Aviv, Hamashbir 4")
    rent: int = Field(description="The rent of the apartment e.g. 6200")


class ApartmentPostEnricher:

    async def enrich(self, apartment_post: ApartmentPost):
        messages = [
            {
                "role": "system",
                "content": "You are an expert data extraction assistant. Your task is to accurately extract all specified entities from the user's message and return them in the requested JSON format.",
            },
            {
                "role": "user",
                "content": f"Extract from the text the number of rooms, location and rent - {apartment_post.post_original_text}",
            }
        ]

        response = openai.responses.parse(
            model="gpt-5-mini-2025-08-07",
            input=messages,
            text_format=ApartmentData,
        )
        apartment_data = response.output_parsed

        try:
            # Log warnings for missing or default values
            if not apartment_data.rooms:
                logger.warning(
                    "Could not extract number of rooms from the post, setting it to 0"
                )

            if not apartment_data.location or apartment_data.location == "unknown":
                logger.info(
                    "Could not extract location from the post, setting it to none"
                )

            if not apartment_data.rent:
                logger.info("Could not extract rent from the post")

            # Set the values on the apartment post
            apartment_post.rooms = apartment_data.rooms
            apartment_post.location = apartment_data.location
            
            if not apartment_post.rent:
                # We might already have a rent, but if not, we can set it from the extracted data
                apartment_post.rent = apartment_data.rent

            return apartment_post
        except Exception:
            logger.exception(
                f"Openai response failed to parse correctly the following text - \n {apartment_post.post_original_text}"
            )
            raise EnrichApartmentPostError(
                f"Could not extract data from post text - \n {apartment_post.post_original_text}"
            )
