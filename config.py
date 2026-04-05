import os

BOT_TOKEN = os.environ["BOT_TOKEN"]
API_URL = "https://ldf3.in/api/stream"

# Path or URL to the image sent with /start
# Use a local file path: "assets/banner.jpg"
# Or a public URL: "https://example.com/banner.jpg"
# Set to None to send text only
START_IMAGE = os.environ.get("START_IMAGE", None)
