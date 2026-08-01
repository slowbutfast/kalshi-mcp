"""SQLAlchemy ORM models for the tennis prediction database."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Column, Integer, String, Float, Date, DateTime, ForeignKey, JSON, UniqueConstraint
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Player(Base):
    """Canonical player record."""
    
    __tablename__ = 'players'
    
    player_id = Column(Integer, primary_key=True, autoincrement=True)
    atp_id = Column(String(50), unique=True, nullable=True)
    name = Column(String(100), nullable=False)
    hand = Column(String(10), nullable=True)
    height_cm = Column(Integer, nullable=True)
    country_code = Column(String(10), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    aliases = relationship("PlayerAlias", back_populates="player")
    ratings = relationship("PlayerRating", back_populates="player")


class PlayerAlias(Base):
    """Player name alias mapping external names to canonical player IDs."""
    
    __tablename__ = 'player_aliases'
    
    alias_id = Column(Integer, primary_key=True, autoincrement=True)
    player_id = Column(Integer, ForeignKey('players.player_id'), nullable=False)
    alias_name = Column(String(100), nullable=False, unique=True)
    source = Column(String(50), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    player = relationship("Player", back_populates="aliases")


class Tournament(Base):
    """Tournament information."""
    
    __tablename__ = 'tournaments'
    
    tournament_id = Column(Integer, primary_key=True, autoincrement=True)
    atp_id = Column(String(50), unique=True, nullable=True)
    name = Column(String(200), nullable=False)
    surface = Column(String(20), nullable=True)
    court_type = Column(String(20), nullable=True)
    tour_level = Column(String(20), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    matches = relationship("Match", back_populates="tournament")


class Match(Base):
    """Match result record."""
    
    __tablename__ = 'matches'
    
    match_id = Column(String(100), primary_key=True)
    tournament_id = Column(Integer, ForeignKey('tournaments.tournament_id'), nullable=True)
    match_date = Column(Date, nullable=False)
    winner_id = Column(Integer, ForeignKey('players.player_id'), nullable=True)
    loser_id = Column(Integer, ForeignKey('players.player_id'), nullable=True)
    score = Column(String(100), nullable=True)
    best_of = Column(Integer, nullable=True)
    round = Column(String(20), nullable=True)
    duration_minutes = Column(Integer, nullable=True)
    winner_rank = Column(Integer, nullable=True)
    loser_rank = Column(Integer, nullable=True)
    stats = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    tournament = relationship("Tournament", back_populates="matches")
    winner = relationship("Player", foreign_keys=[winner_id])
    loser = relationship("Player", foreign_keys=[loser_id])


class PlayerRating(Base):
    """Player ELO rating snapshot for a given date."""
    
    __tablename__ = 'player_ratings'
    
    rating_id = Column(Integer, primary_key=True, autoincrement=True)
    player_id = Column(Integer, ForeignKey('players.player_id'), nullable=False)
    rating_date = Column(Date, nullable=False)
    overall_elo = Column(Float, nullable=False)
    hard_elo = Column(Float, nullable=False)
    clay_elo = Column(Float, nullable=False)
    grass_elo = Column(Float, nullable=False)
    matches_played = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        UniqueConstraint('player_id', 'rating_date', name='uq_player_rating_date'),
    )
    
    # Relationships
    player = relationship("Player", back_populates="ratings")


class PipelineMetadata(Base):
    """Pipeline metadata key-value store."""
    
    __tablename__ = 'pipeline_metadata'
    
    key = Column(String(100), primary_key=True)
    value = Column(String, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
