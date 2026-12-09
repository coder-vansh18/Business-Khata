import concurrent.futures
import os
import uuid
from datetime import date
from decimal import Decimal
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.models.base import ZERO_QTY
from app.models.costing import CostAllocation, PurchaseLot
from app.schemas.auth import UserRegister
from app.schemas.transaction import SaleOrPurchaseCreate, TransactionItemIn
from app.services.accounting_service import create_sale_or_purchase
from app.services.auth_service import register_user_and_business


def test_production_settings_validation():
    with pytest.raises(ValueError, match="SQLite is not permitted"):
        Settings(ENVIRONMENT="production", DATABASE_URL="sqlite:///./test.db", SECRET_KEY="x" * 40)

    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(
            ENVIRONMENT="production",
            DATABASE_URL="postgresql://user:pass@localhost/db",
            SECRET_KEY="dev-secret-key-short",
        )

    s = Settings(
        ENVIRONMENT="production",
        DATABASE_URL="postgres://user:pass@ep-host.neon.tech/neondb?sslmode=require",
        SECRET_KEY="a" * 64,
        CORS_ORIGINS="https://khata.vercel.app,https://custom.example.com",
    )
    assert s.DATABASE_URL.startswith("postgresql+psycopg://")
    assert s.CORS_ORIGINS == ["https://khata.vercel.app", "https://custom.example.com"]


@pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL", "").startswith("postgresql"),
    reason="Requires live PostgreSQL 16 (set TEST_DATABASE_URL)",
)
def test_postgresql_concurrent_fifo_row_locking(db_session):
    """
    Executes two concurrent 30-unit sales against a single 40-unit purchase lot
    on PostgreSQL 16 using SELECT ... FOR UPDATE.
    """
    pg_url = os.environ["TEST_DATABASE_URL"]
    if pg_url.startswith("postgres://"):
        pg_url = pg_url.replace("postgres://", "postgresql+psycopg://", 1)
    elif pg_url.startswith("postgresql://") and "+psycopg" not in pg_url:
        pg_url = pg_url.replace("postgresql://", "postgresql+psycopg://", 1)

    engine = create_engine(pg_url, pool_size=5, max_overflow=5, future=True)
    SessionMaker = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

    with SessionMaker() as db:
        user, biz, _ = register_user_and_business(
            db,
            UserRegister(
                email=f"pg_race_{uuid.uuid4().hex[:8]}@khata.in",
                full_name="PG Race Owner",
                password="Password123!",
                business_name="PG Race Biz",
            ),
        )
        create_sale_or_purchase(
            db,
            biz.id,
            user.id,
            "purchase",
            SaleOrPurchaseCreate(
                transaction_date=date.today(),
                items=[TransactionItemIn(item_name="PG Stone", unit="Packets", quantity=Decimal("40"), rate=Decimal("24"))],
                paid_amount=Decimal("0"),
            ),
        )
        biz_id, user_id = biz.id, user.id

    def run_concurrent_sale():
        with SessionMaker() as s_db:
            return create_sale_or_purchase(
                s_db,
                biz_id,
                user_id,
                "sale",
                SaleOrPurchaseCreate(
                    transaction_date=date.today(),
                    items=[TransactionItemIn(item_name="PG Stone", unit="Packets", quantity=Decimal("30"), rate=Decimal("35"))],
                    paid_amount=Decimal("0"),
                ),
            )

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(run_concurrent_sale)
        f2 = pool.submit(run_concurrent_sale)
        tx1, tx2 = f1.result(), f2.result()

    assert Decimal(tx1.total_cogs) + Decimal(tx2.total_cogs) == Decimal("960.00")
    assert tx1.has_incomplete_cost or tx2.has_incomplete_cost

    with SessionMaker() as verify_db:
        lot = verify_db.scalar(select(PurchaseLot).where(PurchaseLot.business_id == biz_id))
        allocs = verify_db.scalars(select(CostAllocation).where(CostAllocation.business_id == biz_id)).all()
        assert Decimal(lot.remaining_quantity) == ZERO_QTY
        assert sum(Decimal(a.allocated_quantity) for a in allocs) == Decimal("40.0000")
