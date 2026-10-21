"""Atomic candidate preferences; absent consent always denies hosted processing."""

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.infrastructure.models import Consent, new_id, now


def read_consent(db: Session, user_id: str) -> Consent | None:
    return db.scalar(
        select(Consent).where(Consent.user_id == user_id).execution_options(populate_existing=True)
    )


def hosted_allowed(db: Session, user_id: str) -> bool:
    # Column reads bypass the identity map, including during a long-running operation.
    return db.scalar(select(Consent.hosted_processing).where(Consent.user_id == user_id)) is True


def save_consent(
    db: Session,
    user_id: str,
    hosted: bool | None = None,
    memory: bool = False,
    expected_revision: int | None = None,
) -> Consent:
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    statement = insert(Consent).values(
        id=new_id(),
        user_id=user_id,
        hosted_processing=hosted if hosted is not None else False,
        long_term_memory=memory if hosted is not None else False,
        updated_at=now(),
        revision=1,
    )
    if hosted is None or expected_revision is not None:
        db.execute(statement.on_conflict_do_nothing(index_elements=[Consent.user_id]))
        if hosted is not None:
            result = db.execute(
                update(Consent)
                .where(Consent.user_id == user_id, Consent.revision == expected_revision)
                .values(
                    hosted_processing=hosted,
                    long_term_memory=memory,
                    updated_at=now(),
                    revision=Consent.revision + 1,
                )
                .returning(Consent.id)
            )
            if result.scalar_one_or_none() is None:
                db.rollback()
                raise HTTPException(
                    409,
                    "Preferences changed in another tab. Reload saved preferences before saving.",
                )
    else:
        db.execute(
            statement.on_conflict_do_update(
                index_elements=[Consent.user_id],
                set_={
                    "hosted_processing": hosted,
                    "long_term_memory": memory,
                    "updated_at": now(),
                    "revision": Consent.revision + 1,
                },
            )
        )
    db.commit()
    consent = read_consent(db, user_id)
    assert consent is not None
    return consent
