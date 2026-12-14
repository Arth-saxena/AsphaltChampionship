import asyncio
from aiohttp import web
import os
import discord
from discord.ext import commands
from dotenv import load_dotenv
from discord import app_commands
from api import get_events,get_leaderboard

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


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    print("Asphalt Championship bot is online!")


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
