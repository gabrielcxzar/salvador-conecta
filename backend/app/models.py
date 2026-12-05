from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import Boolean, Column, String, Float, Integer, DateTime, ForeignKey, JSON, Text
from .db import Base

def uid(): return str(uuid4())
def now(): return datetime.now(timezone.utc)
class Occurrence(Base):
    __tablename__ = 'occurrences'
    id = Column(String, primary_key=True, default=uid)
    origin = Column(String, nullable=False, index=True)
    category = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    severity = Column(String, nullable=False)
    lat = Column(Float, nullable=False)
    lon = Column(Float, nullable=False)
    location_source = Column(String, nullable=False)
    location_verified = Column(Boolean, default=False, nullable=False)
    status = Column(String, default='pending_review', nullable=False)
    impact = Column(String, default='unknown', nullable=False)
    vulnerability = Column(String, nullable=True)
    immediate_risk = Column(Boolean, default=False, nullable=False)
    priority_score = Column(Integer, default=0, nullable=False)
    priority_factors = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=now, onupdate=now, nullable=False)
class Job(Base):
    __tablename__ = 'jobs'
    id = Column(String, primary_key=True, default=uid)
    origin = Column(String, nullable=False)
    provider = Column(String, nullable=False)
    status = Column(String, nullable=False, default='queued')
    result = Column(JSON, default=dict)
    error_code = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=now)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    media_kind = Column(String, nullable=True)
class Evidence(Base):
    __tablename__ = 'evidence'
    id = Column(String, primary_key=True, default=uid)
    occurrence_id = Column(String, ForeignKey('occurrences.id'), nullable=False, index=True)
    job_id = Column(String, ForeignKey('jobs.id'), nullable=True)
    image_path = Column(String, nullable=True)
    observed_at = Column(DateTime(timezone=True), default=now, nullable=False)
    captured_at = Column(DateTime(timezone=True), nullable=True)
    uploaded_at = Column(DateTime(timezone=True), nullable=True)
    processed_at = Column(DateTime(timezone=True), nullable=True)
    validated_at = Column(DateTime(timezone=True), nullable=True)
    purpose = Column(String, nullable=True)
    frame_offset_seconds = Column(Float, nullable=True)
    confidence_label = Column(String, nullable=False, default='medium')
    association_status = Column(String, nullable=False, default='confirmed')
    candidate_id = Column(String, ForeignKey('occurrences.id'), nullable=True)
    origin = Column(String, nullable=False)
class StatusEvent(Base):
    __tablename__ = 'status_events'
    id = Column(String, primary_key=True, default=uid)
    occurrence_id = Column(String, ForeignKey('occurrences.id'), nullable=False)
    from_status = Column(String, nullable=True)
    to_status = Column(String, nullable=False)
    note = Column(Text, default='')
    created_at = Column(DateTime(timezone=True), default=now)
class Poi(Base):
    __tablename__ = 'pois'
    id = Column(String, primary_key=True, default=uid)
    name = Column(String, nullable=False)
    type = Column(String, nullable=False)
    lat = Column(Float, nullable=False)
    lon = Column(Float, nullable=False)
    origin = Column(String, nullable=False)
    source = Column(String, nullable=False)
class Video(Base):
    __tablename__ = 'videos'
    id = Column(String, primary_key=True, default=uid)
    job_id = Column(String, ForeignKey('jobs.id'), nullable=False, unique=True)
    path = Column(String, nullable=False)
    duration = Column(Float, nullable=False)
    route = Column(JSON, nullable=False)
    route_origin = Column(String, nullable=False)
    interval_seconds = Column(Float, nullable=False)
    max_frames = Column(Integer, nullable=False)
    frames_done = Column(Integer, default=0, nullable=False)
    frames_total = Column(Integer, default=0, nullable=False)
    frames = Column(JSON, default=list, nullable=False)
    # Declarações do operador; nulas em registros legados (tratadas como desconhecidas).
    media_source = Column(String, nullable=True)
    route_method = Column(String, nullable=True)
    purpose = Column(String, nullable=True)
class Sector(Base):
    __tablename__ = 'sectors'
    id = Column(String, primary_key=True)
    municipality_code = Column(String, nullable=False)
    neighborhood = Column(String, nullable=True)
    situation = Column(String, nullable=True)
    geometry = Column(JSON, nullable=False)
    min_lon = Column(Float, nullable=False)
    min_lat = Column(Float, nullable=False)
    max_lon = Column(Float, nullable=False)
    max_lat = Column(Float, nullable=False)
class SectorIndicator(Base):
    __tablename__ = 'sector_indicators'
    sector_id = Column(String, ForeignKey('sectors.id'), primary_key=True)
    income_mean = Column(Float, nullable=True)
    income_median = Column(Float, nullable=True)
    urban_households = Column(Integer, nullable=True)
    unpaved_households = Column(Integer, nullable=True)
