# Facebook Apartments to Rent Scraper

This project aims to scrape data from various Facebook apartments to rent groups, extract relevant information such as rent, location, and number of rooms using OpenAI Function Calling API, filter it based on user requirements, and send the relevant apartments to a predefined Telegram group.

The application operates as a persistent background process that runs continuously. The main logic executes every few hours (as defined in `apartments_finder/main.py`), ensuring that you receive regular updates on new apartments without manual intervention.

## Table of Contents

- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Deployment](#deployment)
- [License](#license)

## Installation

1. Clone the repository:

   ```shell
   git clone https://github.com/ommr101/apartments-finder.git
   ```

2. Install the required dependencies:

   ```shell
   pip install -r requirements.txt
   ```

## Configuration

The `apartments_finder_config.json` configuration file is used to define the settings and filters for the Apartments Finder program. It allows you to customize the parameters for apartment and post filtering.

```json
{
  "apartment_filters": [
    {
      "min_rooms": 0,
      "max_rooms": 10,
      "min_rent": 5000,
      "max_rent": 8000
    }
  ],
  "post_filters": [
    {
      "words_to_ignore_post_on": [
        "מחפש",
        "מחפשת"
      ],
      "max_post_minutes_difference": 720,
      "max_post_text_len": 1500
    }
  ],
  "max_posts_to_enrich_in_run": 200,
  "posts_per_group_limit": 20,
  "total_posts_limit": 300
}
```

### Configuration Parameters

The configuration file consists of the following parameters:

#### `apartment_filters`

- `min_rooms`: The minimum number of rooms an apartment must have.
- `max_rooms`: The maximum number of rooms an apartment must have.
- `min_rent`: The minimum rent amount for an apartment.
- `max_rent`: The maximum rent amount for an apartment.

These parameters define the filters for selecting apartments based on the number of rooms and rent range.

#### `post_filters`

- `words_to_ignore_post_on`: A list of words to ignore when processing apartment posts. These words are typically irrelevant and can be used to exclude certain posts.
- `max_post_minutes_difference`: The maximum allowed time difference in minutes between the current time and the timestamp of an apartment post. Posts older than this time limit will be ignored.
- `max_post_text_len`: The maximum allowed length of the text content in an apartment post. Posts exceeding this limit will be ignored.

These parameters define the filters for selecting and processing apartment posts.

#### `max_posts_to_enrich_in_run`

The maximum number of apartment posts to enrich in a single run of the program. Enriching refers to using OpenAI API to enrich a post with rent, location and rooms extracted from the post text.

#### `posts_per_group_limit`

A limit on the number of apartment posts to process in a single Facebook group.

#### `total_posts_limit`

The overall limit on the number of apartment posts to process. Once this limit is reached, the program will stop processing further posts.

### Environment Variables Configuration

Set up the following environment variables using a `.env` file (should be located in the root directory) or any other way according to the following table:

| Variable | Description |
| :--- | :--- |
| `OPENAI_API_KEY` | The API key for the OpenAI service. |
| `TELEGRAM_BOT_API_KEY` | The API key for the Telegram Bot service. |
| `TELEGRAM_BOT_APARTMENTS_GROUP_CHAT_ID` | The ID of the Telegram group to send the filtered apartments to. |
| `TELEGRAM_BOT_APARTMENTS_LOGS_GROUP_CHAT_ID` | The ID of the Telegram group for logging purposes (Optional). |
| `BRIGHTDATA_API_TOKEN` | The API token for BrightData. |
| `BRIGHTDATA_DATASET_ID` | The dataset ID for BrightData. |
| `FACEBOOK_GROUP_URLS` | A comma-separated list of Facebook group URLs to scrape apartment posts from. |

## Usage

Once all the configuration is set, run the main script:

```shell
python apartments_finder/main.py
```

*Note: Ensure your `PYTHONPATH` acts correctly so that imports work, or run from the root directory.*

### Operation Mode

The application is designed to run continuously in a loop:
- **Interval**: It runs every 3 hours.
- **Operating Hours**: It only runs between **09:00 and 23:00 Israel Time**.
- **Sleep Mode**: If the current time is outside of operating hours, the application will sleep until the next valid start time (09:00 the next day).

This ensures that the bot respects quiet hours and operates efficiently.

## Deployment

You can deploy this application locally using Docker or to the cloud using Fly.io.

### Local Deployment with Docker

1. **Build the Docker image:**

   ```shell
   docker build -t apartments-finder .
   ```

2. **Run the container:**
   You need to pass the environment variables to the container. You can do this by using a `.env` file:

   ```shell
   docker run --env-file .env apartments-finder
   ```

### Deployment to Fly.io

1. **Install flyctl:**
   If you haven't already, install the Fly.io command-line tool `flyctl` following the [official instructions](https://fly.io/docs/hands-on/install-flyctl/).

2. **Login to Fly.io:**

   ```shell
   fly auth login
   ```

3. **Set Secrets:**
   Set the required secrets in Fly.io using the following command:

   ```shell
   fly secrets set OPENAI_API_KEY=your_key \
       TELEGRAM_BOT_API_KEY=your_key \
       TELEGRAM_BOT_APARTMENTS_GROUP_CHAT_ID=your_id \
       BRIGHTDATA_API_TOKEN=your_token \
       BRIGHTDATA_DATASET_ID=your_id \
       FACEBOOK_GROUP_URLS=your_urls
   ```

4. **Deploy:**
   Deploy the application:

   ```shell
   fly deploy
   ```

## License

This project is licensed under the [GPLv3 License](LICENSE). Feel free to modify and distribute this code as per the terms of the license, ensuring that you also share your improvements with the community.
