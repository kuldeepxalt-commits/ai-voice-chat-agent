"""
Serenova AI — Database Layer
SQLAlchemy async setup with User and Conversation tables.
"""

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import String, Text, DateTime, ForeignKey, Integer, Index, text, inspect
from datetime import datetime, timezone
from config import get_settings


# ──────────────────────────────────────────────────────────────
#  Base & Engine
# ──────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


settings = get_settings()
engine = create_async_engine(settings.database_url, echo=settings.debug)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


# ──────────────────────────────────────────────────────────────
#  Models
# ──────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    conversations: Mapped[list["Conversation"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, email='{self.email}')>"


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        Index("ix_conversations_conv_channel", "conversation_id", "channel"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True, index=True
    )
    conversation_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    # Separate memory for text vs voice so the two UIs never share context.
    channel: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="text",
        index=True,
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    ai_response: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    user: Mapped[User | None] = relationship(back_populates="conversations")

    def __repr__(self) -> str:
        return f"<Conversation(id={self.id}, conversation_id='{self.conversation_id}')>"


# ──────────────────────────────────────────────────────────────
#  Database Lifecycle
# ──────────────────────────────────────────────────────────────

def _migrate_add_channel_column(sync_conn):
    insp = inspect(sync_conn)
    if "conversations" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("conversations")}
    if "channel" in cols:
        return
    sync_conn.execute(
        text(
            "ALTER TABLE conversations ADD COLUMN channel VARCHAR(16) NOT NULL DEFAULT 'text'"
        )
    )


async def init_db():
    """Create all tables on startup."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_migrate_add_channel_column)


async def get_db() -> AsyncSession:
    """Dependency: yield a database session."""
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
