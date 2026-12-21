from sqlalchemy import Column, Integer, String, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship

from app.db import Base


class Match(Base):
    __tablename__ = "matches"

    id = Column(String, primary_key=True)
    title = Column(String, nullable=False)
    status = Column(String, nullable=False, default="live")
    innings = Column(Integer, nullable=False, default=1)
    over = Column(Integer, nullable=False, default=0)
    legal_in_over = Column(Integer, nullable=False, default=0)
    batter_idx = Column(Integer, nullable=False, default=0)
    bowler_idx = Column(Integer, nullable=False, default=0)

class Ball(Base):
    __tablename__ = "balls"
    __table_args__ = (UniqueConstraint("match_id", "seq", name="uq_match_seq"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(String, ForeignKey("matches.id"), nullable=False, index=True)
    seq = Column(Integer, nullable=False)
    innings = Column(Integer, nullable=False, default=1)
    over = Column(Integer, nullable=False)
    ball_in_over = Column(Integer, nullable=False)
    batter = Column(String, nullable=False)
    bowler = Column(String, nullable=False)
    runs = Column(Integer, nullable=False, default=0)
    extras = Column(String, nullable=True)
    is_legal = Column(Integer, nullable=False, default=1)
    wicket = Column(Integer, nullable=False, default=0)
    commentary = Column(String, nullable=True)
    created_at = Column(String, nullable=False)