
from pydantic import BaseModel, EmailStr, Field
from datetime import datetime,date

class PlayerRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    game_uid: str = Field(min_length=3, max_length=100)
    current_username: str = Field(min_length=1, max_length=100)


class PlayerLogin(BaseModel):
    email: EmailStr
    password: str


class PlayerResponse(BaseModel):
    id: int
    email: EmailStr
    game_uid: str
    current_username: str
    is_admin: bool
    model_config={"from_attributes": True}

class EventCreate(BaseModel):
    track_name: str = Field(min_length=1, max_length=150)
    car_name: str = Field(min_length=1, max_length=150)
    event_date: date


class EventResponse(BaseModel):
    id: int
    track_name: str
    car_name: str
    starts_at: datetime
    ends_at: datetime
    status: str

    model_config = {"from_attributes": True}
