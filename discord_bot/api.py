
import os
import httpx
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "https://asphaltchampionship.onrender.com"
)

API_EMAIL = os.getenv("API_EMAIL")
API_PASSWORD = os.getenv("API_PASSWORD")

_access_token = None


async def login():
    global _access_token

    if not API_EMAIL or not API_PASSWORD:
        raise ValueError("API credentials missing from .env")

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{API_BASE_URL}/auth/login",
            json={
                "email": API_EMAIL,
                "password": API_PASSWORD
            },
            timeout=15
        )

        response.raise_for_status()

        _access_token = response.json()["access_token"]

        print("Successfully authenticated with Asphalt API!")


async def api_get(endpoint):
    global _access_token

    if not _access_token:
        await login()

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{API_BASE_URL}{endpoint}",
            headers={
                "Authorization": f"Bearer {_access_token}"
            },
            timeout=15
        )

        # Refresh token and retry if expired
        if response.status_code == 401:
            await login()

            response = await client.get(
                f"{API_BASE_URL}{endpoint}",
                headers={
                    "Authorization": f"Bearer {_access_token}"
                },
                timeout=15
            )

        response.raise_for_status()
        return response.json()


async def get_events():
    return await api_get("/events")


async def get_leaderboard(event_id: int):
    return await api_get(f"/leaderboard/{event_id}")
