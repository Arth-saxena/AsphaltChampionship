import asyncio
from aiohttp import web
import os
import discord
from discord.ext import commands
from dotenv import load_dotenv
from discord import app_commands
from api import get_events,get_leaderboard
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from apscheduler.schedulers.asyncio import AsyncIOScheduler

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")

if not TOKEN:
    raise ValueError("DISCORD_TOKEN not found in .env file")


class AsphaltBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(
            command_prefix="!",
            intents=intents
        )

    async def setup_hook(self):
        await self.tree.sync()
        print("Slash commands synced!")


bot = AsphaltBot()
IST = ZoneInfo("Asia/Kolkata")

RESULTS_CHANNEL_ID = 1581296640709369987

scheduler = AsyncIOScheduler(
    timezone=IST
)


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    print("Asphalt Championship bot is online!")

    if not scheduler.running:
        await start_scheduler()

    await announce_yesterday_results()    

@bot.tree.command(
    name="ping",
    description="Check if Asphalt Championship bot is online"
)
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(
        "🏁 Asphalt Championship bot is online!"
    )


@bot.tree.command(
    name="challengevent",
    description="View championship events"
)
async def event(interaction: discord.Interaction):
    await interaction.response.defer()

    try:
        events = await get_events()

        if not events:
            await interaction.followup.send(
                "No championship events found."
            )
            return

        embed = discord.Embed(
            title="🏁 Asphalt Championship Events",
            color=discord.Color.gold()
        )

        for item in events:
            embed.add_field(
                name=f"Event #{item['id']} - {item['track_name']}",
                value=(
                    f"🚗 Car: **{item['car_name']}**\n"
                    f"📌 Status: **{item['status'].upper()}**\n"
                    f"🟢 Starts: {item['starts_at'].replace('T', ' ')}\n"
                    f"🔴 Ends: {item['ends_at'].replace('T', ' ')}"
                ),
                inline=False
            )

        await interaction.followup.send(embed=embed)

    except Exception as error:
        print(f"Event command error: {error}")
        await interaction.followup.send(
            "Could not retrieve events. Is the FastAPI backend running?"
        )


@bot.tree.command(
    name="currentevent",
    description="View the currently active championship event"
)
async def currentevent(interaction: discord.Interaction):
    await interaction.response.defer()

    try:
        events = await get_events()

        current = next(
            (event for event in events if event["status"] == "open"),
            None
        )

        if not current:
            current = next(
                (event for event in events if event["status"] == "scheduled"),
                None
            )

        if not current:
            await interaction.followup.send(
                "🏁 There is no active or upcoming event."
            )
            return

        status = current["status"].upper()

        embed = discord.Embed(
            title="🏁 CURRENT CHAMPIONSHIP EVENT",
            color=discord.Color.green() if status == "OPEN" else discord.Color.gold()
        )

        embed.add_field(
            name="🛣️ Track",
            value=current["track_name"],
            inline=False
        )

        embed.add_field(
            name="🚗 Required Car",
            value=current["car_name"],
            inline=False
        )

        embed.add_field(
            name="📌 Status",
            value=status,
            inline=True
        )

        embed.add_field(
            name="🟢 Starts",
            value=current["starts_at"].replace("T", " "),
            inline=True
        )

        embed.add_field(
            name="🔴 Ends",
            value=current["ends_at"].replace("T", " "),
            inline=True
        )

        await interaction.followup.send(embed=embed)

    except Exception as error:
        print(f"Current event error: {error}")
        await interaction.followup.send(
            "Could not retrieve the current event."
        )


@bot.tree.command(
    name="leaderboard",
    description="View the rankings for a championship event"
)
@app_commands.describe(event_id="The championship event ID")
async def leaderboard(
    interaction: discord.Interaction,
    event_id: int
):
    await interaction.response.defer()

    try:
        data = await get_leaderboard(event_id)
        rankings = data["leaderboard"]

        if not rankings:
            await interaction.followup.send(
                f"🏁 No submissions yet for Event #{event_id}."
            )
            return

        embed = discord.Embed(
            title=f"🏆 {data['track_name']} Leaderboard",
            description=(
                f"🚗 **Car:** {data['car_name']}\n"
                f"🏁 **Event:** #{data['event_id']}"
            ),
            color=discord.Color.gold()
        )

        medals = ["🥇", "🥈", "🥉"]

        for player in rankings[:15]:
            rank = player["rank"]
            medal = medals[rank - 1] if rank <= 3 else f"`#{rank}`"

            embed.add_field(
                name=f"{medal} {player['username']}",
                value=(
                    f"⏱️ **{player['formatted_time']}**\n"
                    f"🆔 UID: `{player['game_uid']}`\n"
                    f"🔄 Attempts: {player['attempts']}"
                ),
                inline=False
            )

        embed.set_footer(
            text="Asphalt Championship • Top 15 Racers"
        )

        await interaction.followup.send(embed=embed)

    except Exception as error:
        print(f"Leaderboard error: {error}")
        await interaction.followup.send(
            "Could not retrieve the leaderboard. Check the event ID."
        )


@bot.tree.command(
    name="testresults",
    description="Test yesterday's race results announcement"
)
async def testresults(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)

    await announce_yesterday_results(test_latest=False)

    await interaction.followup.send(
        "✅ Results announcement test completed. Check the results channel and Render logs.",
        ephemeral=True
    )
async def announce_yesterday_results(test_latest=False):
    try:
        now = datetime.now(IST)
        yesterday = now.date() - timedelta(days=1)

        events = await get_events()
        selected_events = []
        leaderboard_cache = {}

        if test_latest:
            # Find the latest event that has submissions.
            for event in events:
                data = await get_leaderboard(event["id"])

                if data["leaderboard"]:
                    leaderboard_cache[event["id"]] = data
                    selected_events.append(event)

            if selected_events:
                selected_events.sort(
                    key=lambda e: datetime.fromisoformat(
                        e["starts_at"]
                    ),
                    reverse=True
                )
                selected_events = selected_events[:1]

        else:
            # Find yesterday's midnight-to-midnight event.
            for event in events:
                starts_at = datetime.fromisoformat(event["starts_at"])
                ends_at = datetime.fromisoformat(event["ends_at"])

                if starts_at.tzinfo is None:
                    starts_at = starts_at.replace(tzinfo=IST)

                if ends_at.tzinfo is None:
                    ends_at = ends_at.replace(tzinfo=IST)

                if (
                    starts_at.date() == yesterday
                    and ends_at.date() == now.date()
                ):
                    selected_events.append(event)

        if not selected_events:
            print("No matching event found.")
            return

        channel = bot.get_channel(RESULTS_CHANNEL_ID)

        if channel is None:
            channel = await bot.fetch_channel(RESULTS_CHANNEL_ID)

        for event in selected_events:
            event_id = event["id"]

            # Check recent messages to prevent duplicate announcements.
            already_announced = False

            async for message in channel.history(limit=100):
                if (
                    message.author == bot.user
                    and message.embeds
                    and message.embeds[0].footer
                    and message.embeds[0].footer.text
                    == f"Asphalt Championship • Event #{event_id}"
                ):
                    already_announced = True
                    break

            if already_announced:
                print(f"Event #{event_id} was already announced.")
                continue

            data = leaderboard_cache.get(event_id)

            if data is None:
                data = await get_leaderboard(event_id)

            rankings = data["leaderboard"]

            event_date = datetime.fromisoformat(
                event["starts_at"]
            ).date()

            embed = discord.Embed(
                title="🏆 ASPHALT CHAMPIONSHIP — DAILY RESULTS",
                description=(
                    f"🛣️ **Track:** {data['track_name']}\n"
                    f"🚗 **Car:** {data['car_name']}\n"
                    f"📅 **Date:** {event_date.strftime('%d %B %Y')}\n"
                    f"🏁 **Event:** #{event_id}"
                ),
                color=discord.Color.gold()
            )

            if not rankings:
                embed.add_field(
                    name="No submissions",
                    value="Nobody submitted a race time for this event.",
                    inline=False
                )
            else:
                medals = ["🥇", "🥈", "🥉"]

                for player in rankings[:15]:
                    rank = player["rank"]

                    position = (
                        medals[rank - 1]
                        if 1 <= rank <= 3
                        else f"#{rank}"
                    )

                    embed.add_field(
                        name=f"{position} {player['username']}",
                        value=(
                            f"⏱️ **{player['formatted_time']}**\n"
                            f"🆔 UID: `{player['game_uid']}`\n"
                            f"🔄 Attempts: {player['attempts']}"
                        ),
                        inline=False
                    )

            embed.set_footer(
                text=f"Asphalt Championship • Event #{event_id}"
            )

            content = (
                "🧪 **TEST ANNOUNCEMENT — Race results preview!**"
                if test_latest
                else "🏁 **Yesterday's race results are here!**"
            )

            await channel.send(content=content, embed=embed)

            print(f"Successfully announced Event #{event_id}")

    except Exception as error:
        print(f"Daily results announcement error: {error}")

async def start_scheduler():
    scheduler.add_job(
        announce_yesterday_results,
        trigger="cron",
        hour=0,
        minute=5,
        id="daily_race_results",
        replace_existing=True,
        misfire_grace_time=3600
    )

    scheduler.start()

    print("Daily results scheduler started for 12:05 AM IST.")
async def health(request):
    return web.json_response({
        "status": "online",
        "bot": "Asphalt Championship"
    })


async def main():
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)

    port = int(os.getenv("PORT", 10000))

    runner = web.AppRunner(app)
    await runner.setup()

    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

    print(f"Health server running on port {port}")

    try:
        await bot.start(TOKEN)
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
