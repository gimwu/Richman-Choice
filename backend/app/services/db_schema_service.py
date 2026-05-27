from sqlalchemy import text
from sqlalchemy.orm import Session


def ensure_domain_tables(db: Session) -> None:
    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS assets (
                id TEXT PRIMARY KEY,
                symbol TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                asset_type TEXT NOT NULL DEFAULT 'equity',
                market TEXT NOT NULL DEFAULT 'CN',
                currency TEXT NOT NULL DEFAULT 'CNY',
                is_active BOOLEAN NOT NULL DEFAULT TRUE
            );
            """
        )
    )
    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS asset_prices (
                asset_id TEXT NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
                ts DATE NOT NULL,
                open DOUBLE PRECISION,
                high DOUBLE PRECISION,
                low DOUBLE PRECISION,
                close DOUBLE PRECISION NOT NULL,
                volume DOUBLE PRECISION,
                source TEXT NOT NULL DEFAULT 'akshare',
                PRIMARY KEY (asset_id, ts)
            );
            """
        )
    )
    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS asset_groups (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                owner_user_id TEXT,
                created_at TIMESTAMP NOT NULL DEFAULT NOW()
            );
            """
        )
    )
    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS asset_group_members (
                id BIGSERIAL PRIMARY KEY,
                group_id TEXT NOT NULL REFERENCES asset_groups(id) ON DELETE CASCADE,
                member_type TEXT NOT NULL,
                member_id TEXT NOT NULL,
                weight DOUBLE PRECISION NOT NULL
            );
            """
        )
    )
    db.execute(
        text(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS uq_group_member
            ON asset_group_members(group_id, member_type, member_id);
            """
        )
    )
    db.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS group_nav_daily (
                group_id TEXT NOT NULL REFERENCES asset_groups(id) ON DELETE CASCADE,
                ts DATE NOT NULL,
                nav DOUBLE PRECISION NOT NULL,
                source TEXT NOT NULL DEFAULT 'precomputed',
                PRIMARY KEY (group_id, ts)
            );
            """
        )
    )
    db.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS idx_group_nav_daily_group_ts
            ON group_nav_daily(group_id, ts);
            """
        )
    )
    db.commit()
