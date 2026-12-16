import os
from pathlib import Path
import httpx
from uuid import uuid4
from fastapi import UploadFile, File, Form
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func
from database import engine, test_database_connection
from models import Player,WeeklyEvent,RaceSubmission,DailyResultAnnouncement
from schemas import (PlayerRegister, PlayerLogin, PlayerResponse,EventCreate,EventResponse)
from auth import (hash_password, verify_password, create_access_token,decode_access_token)
from fastapi import Depends
import time
import secrets
import shutil
from datetime import datetime,date, time as datetime_time, timedelta
from zoneinfo import ZoneInfo
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import cloudinary
import cloudinary.uploader
IST = ZoneInfo("Asia/Kolkata")
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

app = FastAPI(
    title="Asphalt Championship API",
    description="Backend for the weekly Asphalt racing championship.",
    version="1.0.0",
)
# Temporary OCR previews (10-minute expiry)
PREVIEW_STORE = {}
PREVIEW_EXPIRY = 600
PREVIEW_DIR = Path("uploads/previews")
PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "https://asphalt-championship.vercel.app",
        "https://asphalt-championship-1296iboyg-arth-saxenas-projects.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Welcome to Asphalt Championship API!",
        "status": "running",
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/database-check")
def database_check():
    try:
        test_database_connection()
        return {
            "status": "connected",
            "database": "asphalt_championship",
        }
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Database connection failed."
        )


@app.post("/auth/register", response_model=PlayerResponse,
          status_code=status.HTTP_201_CREATED)
def register_player(player_data: PlayerRegister):
    db = SessionLocal()

    try:
        email = str(player_data.email).lower().strip()
        game_uid = player_data.game_uid.strip()
        username = player_data.current_username.strip()

        if not game_uid or not username:
            raise HTTPException(
                status_code=400,
                detail="Game UID and username cannot be empty."
            )

        existing_email = db.query(Player).filter(
            Player.email == email
        ).first()

        if existing_email:
            raise HTTPException(
                status_code=409,
                detail="This email is already registered."
            )

        existing_uid = db.query(Player).filter(
            Player.game_uid == game_uid
        ).first()

        if existing_uid:
            raise HTTPException(
                status_code=409,
                detail="This Asphalt UID is already registered."
            )

        new_player = Player(
            email=email,
            password_hash=hash_password(player_data.password),
            game_uid=game_uid,
            current_username=username
        )

        db.add(new_player)
        db.commit()
        db.refresh(new_player)

        return new_player

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email or Asphalt UID is already registered."
        )

    finally:
        db.close()


@app.post("/auth/login")
def login_player(login_data: PlayerLogin):
    db = SessionLocal()

    try:
        email = str(login_data.email).lower().strip()

        player = db.query(Player).filter(
            Player.email == email
        ).first()

        if not player or not verify_password(
            login_data.password,
            player.password_hash
        ):
            raise HTTPException(
                status_code=401,
                detail="Incorrect email or password."
            )

        token = create_access_token(player.id)

        return {
            "access_token": token,
            "token_type": "bearer",
            "player": {
                "id": player.id,
                "email": player.email,
                "game_uid": player.game_uid,
                "current_username": player.current_username,
                "is_admin": player.is_admin
            }
        }

    finally:
        db.close()

# JWT Authentication
bearer_scheme = HTTPBearer()

def get_current_player(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme)
):
    token = credentials.credentials
    player_id = decode_access_token(token)

    if player_id is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired access token."
        )

    db = SessionLocal()

    try:
        player = db.query(Player).filter(Player.id == player_id).first()

        if not player:
            raise HTTPException(
                status_code=401,
                detail="Player account not found."
            )

        return player

    finally:
        db.close()


@app.get("/auth/me", response_model=PlayerResponse)
def get_my_profile(
    current_player: Player = Depends(get_current_player)
):
    return current_player

def get_admin_player(
    current_player: Player = Depends(get_current_player)
):
    if not current_player.is_admin:
        raise HTTPException(
            status_code=403,
            detail="Administrator access required."
        )

    return current_player


@app.post(
    "/events",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED
)
def create_event(
    event_data: EventCreate,
    admin: Player = Depends(get_admin_player)
):
    db = SessionLocal()

    try:
        # Admin selects the date on which the event opens.
        event_date = event_data.event_date

        # Event opens at 10:00 PM IST.
        start_time = datetime.combine(
            event_date,
            datetime_time(0, 0)
        )

        # Event closes at 10:00 PM IST the following day.
        end_time = start_time + timedelta(days=1)

        # Store timestamps as naive IST datetimes,
        # consistent with the existing MySQL DateTime columns.
        start_time = start_time.replace(tzinfo=IST).replace(tzinfo=None)
        end_time = end_time.replace(tzinfo=IST).replace(tzinfo=None)

        # Prevent duplicate events for the same opening date.
        existing_event = db.query(WeeklyEvent).filter(
            WeeklyEvent.starts_at == start_time
        ).first()

        if existing_event:
            raise HTTPException(
                status_code=400,
                detail="An event already exists for this date."
            )

        new_event = WeeklyEvent(
            track_name=event_data.track_name.strip(),
            car_name=event_data.car_name.strip(),
            starts_at=start_time,
            ends_at=end_time,
            status="scheduled"
        )

        db.add(new_event)
        db.commit()
        db.refresh(new_event)

        return new_event

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()




@app.get("/events", response_model=list[EventResponse])
def get_events(current_player: Player = Depends(get_current_player)):
    db = SessionLocal()

    try:
        now = datetime.now(IST).replace(tzinfo=None)

        events = (
            db.query(WeeklyEvent)
            .order_by(WeeklyEvent.starts_at.desc())
            .all()
        )

        for event in events:
            if now < event.starts_at:
                event.status = "scheduled"
            elif event.starts_at <= now < event.ends_at:
                event.status = "open"
            else:
                event.status = "closed"

        db.commit()

        # Convert database objects into independent response objects
        result = [
            EventResponse.model_validate(event)
            for event in events
        ]

        return result

    finally:
        db.close()

UPLOAD_DIR = Path(__file__).resolve().parent / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)




@app.post("/submissions/confirm")
async def confirm_submission(
    preview_id: str = Form(...),
    event_id: int = Form(...),
    current_player: Player = Depends(get_current_player)
):
    preview = PREVIEW_STORE.get(preview_id)

    if not preview:
        raise HTTPException(
            status_code=404,
            detail="Preview not found or already submitted."
        )

    if preview["player_id"] != current_player.id:
        raise HTTPException(
            status_code=403,
            detail="This preview does not belong to your account."
        )

    if preview["event_id"] != event_id:
        raise HTTPException(
            status_code=400,
            detail="Event mismatch. Please upload your screenshot again."
        )

    if time.time() - preview["created_at"] > PREVIEW_EXPIRY:
        Path(preview["screenshot_path"]).unlink(missing_ok=True)
        PREVIEW_STORE.pop(preview_id, None)

        raise HTTPException(
            status_code=410,
            detail="Preview expired. Please upload your screenshot again."
        )

    race_time_ms = preview["race_time_ms"]

    if not isinstance(race_time_ms, int) or race_time_ms <= 0:
        raise HTTPException(400, "Invalid detected race time.")

    db = SessionLocal()
    uploaded_public_id = None
    committed = False

    try:
        event = db.query(WeeklyEvent).filter(
            WeeklyEvent.id == event_id
        ).first()

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Weekly event not found."
            )

        now = datetime.now(IST).replace(tzinfo=None)

        if not (event.starts_at <= now < event.ends_at):
            raise HTTPException(
                status_code=403,
                detail="This event has closed. Your submission cannot be confirmed."
            )

        # Configure Cloudinary
        cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME")
        api_key = os.getenv("CLOUDINARY_API_KEY")
        api_secret = os.getenv("CLOUDINARY_API_SECRET")

        if not all([cloud_name, api_key, api_secret]):
            raise HTTPException(
                status_code=500,
                detail="Cloudinary configuration is missing."
            )

        cloudinary.config(
            cloud_name=cloud_name,
            api_key=api_key,
            api_secret=api_secret,
            secure=True
        )

        # Upload screenshot to Cloudinary
        upload_result = cloudinary.uploader.upload(
            preview["screenshot_path"],
            folder="asphalt-championship/race-submissions",
            public_id=uuid4().hex,
            resource_type="image"
        )

        screenshot_url = upload_result["secure_url"]
        uploaded_public_id = upload_result["public_id"]

        # Save permanent Cloudinary URL in database
        submission = RaceSubmission(
            player_id=current_player.id,
            event_id=event_id,
            race_time_ms=race_time_ms,
            screenshot_path=screenshot_url
        )

        db.add(submission)
        db.commit()
        db.refresh(submission)
        committed = True

        # Remove temporary preview file
        try:
            Path(preview["screenshot_path"]).unlink(missing_ok=True)
        except OSError:
            pass

        PREVIEW_STORE.pop(preview_id, None)

        return {
            "message": "Race submission successful!",
            "submission_id": submission.id,
            "player_id": submission.player_id,
            "event_id": event_id,
            "race_time": preview["race_time"],
            "race_time_ms": submission.race_time_ms
        }

    except Exception:
        db.rollback()

        # Remove uploaded image if database saving failed
        if uploaded_public_id and not committed:
            try:
                cloudinary.uploader.destroy(
                    uploaded_public_id,
                    resource_type="image"
                )
            except Exception:
                pass

        raise

    finally:
        db.close()
@app.get("/leaderboard/{event_id}")
def get_leaderboard(
    event_id: int,
    current_player: Player = Depends(get_current_player)
):
    db = SessionLocal()

    try:
        event = db.query(WeeklyEvent).filter(
            WeeklyEvent.id == event_id
        ).first()

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Weekly event not found."
            )

        results = (
            db.query(
                Player.id.label("player_id"),
                Player.current_username.label("username"),
                Player.game_uid.label("game_uid"),
                func.min(RaceSubmission.race_time_ms).label("best_time_ms"),
                func.count(RaceSubmission.id).label("attempts")
            )
            .join(
                RaceSubmission,
                Player.id == RaceSubmission.player_id
            )
            .filter(RaceSubmission.event_id == event_id)
            .group_by(
                Player.id,
                Player.current_username,
                Player.game_uid
            )
            .order_by(func.min(RaceSubmission.race_time_ms).asc())
            .all()
        )

        leaderboard = []

        for rank, result in enumerate(results, start=1):
            milliseconds = result.best_time_ms
            minutes = milliseconds // 60000
            seconds = (milliseconds % 60000) // 1000
            ms = milliseconds % 1000

            leaderboard.append({
                "rank": rank,
                "player_id": result.player_id,
                "username": result.username,
                "game_uid": result.game_uid,
                "best_time_ms": milliseconds,
                "formatted_time": f"{minutes:02d}:{seconds:02d}.{ms:03d}",
                "attempts": result.attempts
            })

        return {
            "event_id": event_id,
            "track_name": event.track_name,
            "car_name": event.car_name,
            "leaderboard": leaderboard
        }

    finally:
        db.close()

@app.get("/daily-announcement")
def get_daily_announcement(
    current_player: Player = Depends(get_current_player)
):
    db = SessionLocal()

    try:
        today = datetime.now(IST).date()
        yesterday = today - timedelta(days=1)

        # Find yesterday's event (midnight-to-midnight IST)
        yesterday_start = datetime.combine(
            yesterday,
            datetime_time.min
        )
        today_start = datetime.combine(
            today,
            datetime_time.min
        )

        event = db.query(WeeklyEvent).filter(
            WeeklyEvent.starts_at >= yesterday_start,
            WeeklyEvent.starts_at < today_start
        ).first()

        if not event:
            return {
                "show_announcement": False,
                "message": "No event found for yesterday."
            }

        # Check whether this player has already seen today's announcement
        already_seen = db.query(DailyResultAnnouncement).filter(
            DailyResultAnnouncement.player_id == current_player.id,
            DailyResultAnnouncement.shown_on == today
        ).first()

        if already_seen:
            return {
                "show_announcement": False,
                "message": "Announcement already viewed."
            }

        # Record that this player is seeing the announcement
        announcement = DailyResultAnnouncement(
            player_id=current_player.id,
            shown_on=today
        )

        db.add(announcement)

        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return {
                "show_announcement": False,
                "message": "Announcement already viewed."
            }

        # Get yesterday's final leaderboard
        results = (
            db.query(
                Player.id.label("player_id"),
                Player.current_username.label("username"),
                Player.game_uid.label("game_uid"),
                func.min(RaceSubmission.race_time_ms).label("best_time_ms"),
                func.count(RaceSubmission.id).label("attempts")
            )
            .join(
                RaceSubmission,
                Player.id == RaceSubmission.player_id
            )
            .filter(RaceSubmission.event_id == event.id)
            .group_by(
                Player.id,
                Player.current_username,
                Player.game_uid
            )
            .order_by(
                func.min(RaceSubmission.race_time_ms).asc()
            )
            .all()
        )

        leaderboard = []

        for rank, result in enumerate(results, start=1):
            milliseconds = result.best_time_ms
            minutes = milliseconds // 60000
            seconds = (milliseconds % 60000) // 1000
            ms = milliseconds % 1000

            leaderboard.append({
                "rank": rank,
                "player_id": result.player_id,
                "username": result.username,
                "game_uid": result.game_uid,
                "best_time_ms": milliseconds,
                "formatted_time": f"{minutes:02d}:{seconds:02d}.{ms:03d}",
                "attempts": result.attempts
            })

        return {
            "show_announcement": True,
            "date": yesterday.isoformat(),
            "event_id": event.id,
            "track_name": event.track_name,
            "car_name": event.car_name,
            "winner": leaderboard[0] if leaderboard else None,
            "leaderboard": leaderboard
        }

    finally:
        db.close()

@app.get("/admin/players")
def get_all_players(
    admin: Player = Depends(get_admin_player)
):
    db = SessionLocal()

    try:
        players = (
            db.query(
                Player.id,
                Player.email,
                Player.current_username,
                Player.game_uid,
                Player.is_admin,
                func.count(RaceSubmission.id).label("total_submissions")
            )
            .outerjoin(
                RaceSubmission,
                Player.id == RaceSubmission.player_id
            )
            .group_by(
                Player.id,
                Player.email,
                Player.current_username,
                Player.game_uid,
                Player.is_admin
            )
            .order_by(Player.id.asc())
            .all()
        )

        return [
            {
                "id": player.id,
                "email": player.email,
                "username": player.current_username,
                "game_uid": player.game_uid,
                "is_admin": player.is_admin,
                "total_submissions": player.total_submissions
            }
            for player in players
        ]

    finally:
        db.close()




@app.post("/submissions/preview")
async def preview_submission(
    screenshot: UploadFile = File(...),
    event_id: int = Form(...),
    current_player: Player = Depends(get_current_player)
):
    allowed_types = ["image/jpeg", "image/png", "image/webp"]

    if screenshot.content_type not in allowed_types:
        raise HTTPException(400, "Upload JPG, PNG or WEBP.")

    image_bytes = await screenshot.read(5 * 1024 * 1024 + 1)

    if not image_bytes or len(image_bytes) > 5 * 1024 * 1024:
        raise HTTPException(400, "Image must be between 1 byte and 5 MB.")

    db = SessionLocal()

    try:
        event = db.query(WeeklyEvent).filter(
            WeeklyEvent.id == event_id
        ).first()

        if not event:
            raise HTTPException(404, "Weekly event not found.")
        now = datetime.now(IST).replace(tzinfo=None)

        if not (event.starts_at <= now < event.ends_at):
            raise HTTPException(
                status_code=403,
            detail="This event is not currently accepting submissions."
    )
        suffix_map = {
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp"
        }

        suffix = suffix_map[screenshot.content_type]

        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.post(
                f"{os.getenv('OCR_SERVICE_URL', 'http://127.0.0.1:8001')}/ocr/preview",
                files={
                    "screenshot": (
                        f"race{suffix}",
                        image_bytes,
                        screenshot.content_type
                    )
                }
            )

        if response.status_code != 200:
            result = response.json()
            raise HTTPException(
                status_code=response.status_code,
                detail=result.get("detail", "OCR failed.")
            )

        result = response.json()

        race_time = result.get("race_time")
        race_time_ms = result.get("race_time_ms")
        car_name = result.get("car_name")
        results_screen = result.get("results_screen")
        leaderboard_time = result.get("leaderboard_time")
        time_matches = result.get("time_matches")

        if not results_screen:
            raise HTTPException(422, "Invalid race results screenshot.")

        if not race_time or not isinstance(race_time_ms, int) or race_time_ms <= 0:
            raise HTTPException(422, "Invalid race time.")

        if not car_name:
            raise HTTPException(422, "Could not detect car name.")

        if not leaderboard_time:
            raise HTTPException(422, "Could not detect official leaderboard time.")

        # Compare detected car with the weekly event car
        detected_car = "".join(
            char.casefold() for char in car_name if char.isalnum()
        )

        required_car = "".join(
            char.casefold() for char in event.car_name if char.isalnum()
        )

        if detected_car != required_car:
            raise HTTPException(
                422,
                f"Wrong car! Required: {event.car_name}. Detected: {car_name}."
            )

        preview_id = secrets.token_urlsafe(32)

        screenshot_path = PREVIEW_DIR / f"{preview_id}{suffix}"
        screenshot_path.write_bytes(image_bytes)

        PREVIEW_STORE[preview_id] = {
            "player_id": current_player.id,
            "event_id": event.id,
            "race_time": race_time,
            "race_time_ms": race_time_ms,
            "car_name": car_name,
            "results_screen": results_screen,
            "leaderboard_time": leaderboard_time,
            "time_matches": (
    time_matches if time_matches is not None else False
),
            "screenshot_path": str(screenshot_path),
            "created_at": time.time()
        }

        return {
    "preview_id": preview_id,
    "race_time": race_time,
    "race_time_ms": race_time_ms,
    "car_name": car_name,
    "required_car": event.car_name,
    "leaderboard_time": leaderboard_time,
    "validation": {
        "results_screen": True,
        "time_detected": True,
        "car_detected": True,
        "car_matches": True,
        "time_matches": time_matches
    },
    "expires_in_seconds": PREVIEW_EXPIRY,
    "message": "Screenshot passed automatic validation."
}

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="OCR service is unavailable."
        )

    finally:
        db.close()
