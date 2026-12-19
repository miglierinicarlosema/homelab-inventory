from sqlalchemy.orm import Session

from app.database import engine
from app.sessions import purge_expired_sessions


def main():
    with Session(engine) as db:
        removed = purge_expired_sessions(db)
        db.commit()

    print(f"Expired sessions removed: {removed}")


if __name__ == "__main__":
    main()
