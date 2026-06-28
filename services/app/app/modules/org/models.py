from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Table, Column, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

team_member = Table(
    "team_member",
    Base.metadata,
    Column("team_id", ForeignKey("org.team.id"), primary_key=True),
    Column("personnel_id", ForeignKey("org.personnel.id"), primary_key=True),
    schema="org",
)


class Organization(Base):
    """ОРГАНИЗАЦИЯ С ЛИЦЕНЗИОННЫМ КЛЮЧОМ"""

    __tablename__ = "organization"
    __table_args__ = {"schema": "org"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    license_key: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# Пример использования
# org = Organization(id="org-mchs", name="МЧС", license_key="demo-key-mchs")


class Personnel(Base):
    """ПЕРСОНАЛ ОРГАНИЗАЦИИ"""

    __tablename__ = "personnel"
    __table_args__ = {"schema": "org"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("org.organization.id"), nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    access_key: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# Пример использования
# cap = Personnel(id="per-1", org_id="org-mchs", role="captain", name="Иванов", access_key="...")


class Team(Base):
    """КОМАНДА ОРГАНИЗАЦИИ"""

    __tablename__ = "team"
    __table_args__ = {"schema": "org"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("org.organization.id"), nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    captain_id: Mapped[str] = mapped_column(ForeignKey("org.personnel.id"), nullable=False)

    captain: Mapped["Personnel"] = relationship(lazy="selectin", foreign_keys=[captain_id])
    members: Mapped[list["Personnel"]] = relationship(secondary=team_member, lazy="selectin")


# Пример использования
# team = Team(id="team-1", org_id="org-mchs", name="Альфа", captain_id="per-1")


class TeamMember(Base):
    """ЧЛЕНСТВО ОПЕРАТОРА В КОМАНДЕ"""

    __table__ = team_member


# Пример использования
# link = TeamMember(team_id="team-1", personnel_id="per-2")


class Park(Base):
    """ПАРК ДРОНОВ ОРГАНИЗАЦИИ"""

    __tablename__ = "park"
    __table_args__ = {"schema": "org"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("org.organization.id"), nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    items: Mapped[list["ParkItem"]] = relationship(lazy="selectin", cascade="all, delete-orphan")


# Пример использования
# park = Park(id="park-1", org_id="org-mchs", name="Парк Север", available=True)


class ParkItem(Base):
    """ПОЗИЦИЯ ИНВЕНТАРЯ ПАРКА"""

    __tablename__ = "park_item"
    __table_args__ = {"schema": "org"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    park_id: Mapped[str] = mapped_column(ForeignKey("org.park.id"), nullable=False)
    model_code: Mapped[str] = mapped_column(String, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    available_qty: Mapped[int] = mapped_column(Integer, nullable=False)


# Пример использования
# item = ParkItem(id="pit-1", park_id="park-1", model_code="orlan-10", quantity=50, available_qty=50)


class Group(Base):
    """ГРУППА ДРОНОВ ОПЕРАТОРА"""

    __tablename__ = "group"
    __table_args__ = {"schema": "org"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    operator_id: Mapped[str] = mapped_column(ForeignKey("org.personnel.id"), nullable=False)
    team_id: Mapped[str] = mapped_column(ForeignKey("org.team.id"), nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)

    drones: Mapped[list["Drone"]] = relationship(lazy="selectin")


# Пример использования
# group = Group(id="grp-1", operator_id="per-2", team_id="team-1", name="Звено-1")


class Drone(Base):
    """ШТУЧНЫЙ ДРОН ОРГАНИЗАЦИИ"""

    __tablename__ = "drone"
    __table_args__ = {"schema": "org"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("org.organization.id"), nullable=False)
    park_id: Mapped[str] = mapped_column(ForeignKey("org.park.id"), nullable=False)
    model_code: Mapped[str] = mapped_column(String, nullable=False)
    team_id: Mapped[str | None] = mapped_column(ForeignKey("org.team.id"), nullable=True)
    operator_id: Mapped[str | None] = mapped_column(ForeignKey("org.personnel.id"), nullable=True)
    group_id: Mapped[str | None] = mapped_column(ForeignKey("org.group.id"), nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False, default="idle")


# Пример использования
# drone = Drone(id="orlan-10-ab12cd", org_id="org-mchs", park_id="park-1", model_code="orlan-10")
