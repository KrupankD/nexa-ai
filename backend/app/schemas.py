from pydantic import BaseModel, Field
from typing import Literal


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^ @]+@[^ @]+\.[^ @]+$")
    password: str = Field(min_length=10, max_length=128)


class Title(BaseModel):
    title: str = Field(min_length=1, max_length=100)


class Chat(BaseModel):
    mode: str = "General AI Assistant"


class Turn(BaseModel):
    content: str = Field(default="", max_length=12000)
    model: str
    regenerate: bool = False


class Vote(BaseModel):
    rating: Literal[-1, 1]
