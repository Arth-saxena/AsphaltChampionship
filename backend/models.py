from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    BigInteger,
    Index,
    Boolean,
    Date,
    UniqueConstraint
)
from sqlalchemy.sql import func
from sqlalchemy.orm import declarative_base

from database import engine

Base = declarative_base()


# 1. PLAYER ACCOUNTS
class Player(Base):
    __tablename__ = "players"
    is_admin = Column(Boolean, nullable=False, default=False)
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    game_uid = Column(String(100), unique=True, nullable=False, index=True)
    current_username = Column(String(100), nullable=False)
    created_at = Column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )


# 2. PLAYER USERNAME HISTORY
class PlayerNameHistory(Base):
    __tablename__ = "player_name_history"

    id = Column(Integer, primary_key=True, index=True)

    player_id = Column(
        Integer,
        ForeignKey("players.id"),
        nullable=False
    )

    old_username = Column(String(100), nullable=False)
    new_username = Column(String(100), nullable=False)

    changed_at = Column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )


# 3. WEEKLY CHAMPIONSHIP EVENTS
class WeeklyEvent(Base):
    __tablename__ = "weekly_events"

    id = Column(Integer, primary_key=True, index=True)

    track_name = Column(String(150), nullable=False)
    car_name = Column(String(150), nullable=False)

    starts_at = Column(DateTime, nullable=False)
    ends_at = Column(DateTime, nullable=False)

    # scheduled, open, closed, published
    status = Column(
        String(20),
        default="scheduled",
        nullable=False
    )

    created_at = Column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )


# 4. RACE SUBMISSIONS
class RaceSubmission(Base):
    __tablename__ = "race_submissions"

    id = Column(Integer, primary_key=True, index=True)

    player_id = Column(
        Integer,
        ForeignKey("players.id"),
        nullable=False
    )

    event_id = Column(
        Integer,
        ForeignKey("weekly_events.id"),
        nullable=False
    )

    # Race time stored in milliseconds
    race_time_ms = Column(BigInteger, nullable=False)

    screenshot_path = Column(String(500), nullable=False)

    submitted_at = Column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )

    __table_args__ = (
        Index("idx_submission_event_player", "event_id", "player_id"),
    )

# 5. DAILY RESULTS ANNOUNCEMENT TRACKING
class DailyResultAnnouncement(Base):
    __tablename__ = "daily_result_announcements"

    id = Column(Integer, primary_key=True, index=True)

    player_id = Column(
        Integer,
        ForeignKey("players.id"),
        nullable=False
    )

    shown_on = Column(Date, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "player_id",
            "shown_on",
            name="uq_player_daily_announcement"
        ),
    )
# Create all tables after defining all models
Base.metadata.create_all(bind=engine)
