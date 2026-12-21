import csv
import io
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import get_current_user
from app.models import Expense, MenuItem, SaleLine, User
from app.schemas import DayPut
from app.services.clock import today_ist
from app.services.inventory import recompute_shop
from app.services.menu_board import plate_for_item
from app.services.metrics import EXPENSE_CATEGORIES, month_ledger, series
from app.services.units import f2

router = APIRouter(prefix="/api/sales", tags=["sales"])


@router.get("/days")
def get_day(
    sale_date: date | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    day = sale_date or today_ist()
    return _day_payload(db, user.shop_id, day)


@router.put("/days")
def put_day(body: DayPut, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    keys = [(line.menu_item_id, line.channel) for line in body.lines if line.plates > 0]
    if len(keys) != len(set(keys)):
        raise HTTPException(status_code=400, detail="Each dish and channel can only be entered once")
    categories = [expense.category for expense in body.expenses if expense.amount > 0]
    if len(categories) != len(set(categories)):
        raise HTTPException(status_code=400, detail="Each expense category can only be entered once")
    db.query(SaleLine).filter(SaleLine.shop_id == user.shop_id, SaleLine.sale_date == body.sale_date).delete(
        synchronize_session=False
    )
    db.query(Expense).filter(Expense.shop_id == user.shop_id, Expense.expense_date == body.sale_date).delete(
        synchronize_session=False
    )
    db.flush()
    for line in body.lines:
        if line.plates <= 0:
            continue
        item = (
            db.query(MenuItem)
            .filter(MenuItem.shop_id == user.shop_id, MenuItem.id == line.menu_item_id, MenuItem.is_active.is_(True))
            .one_or_none()
        )
        if item is None:
            raise HTTPException(status_code=404, detail="Dish not found")
        plate = plate_for_item(db, user.shop_id, item)
        db.add(
            SaleLine(
                shop_id=user.shop_id,
                sale_date=body.sale_date,
                menu_item_id=item.id,
                channel=line.channel,
                plates=line.plates,
                unit_price=item.selling_price,
                unit_prep_cost=plate.prep_cost,
            )
        )
    for expense in body.expenses:
        if expense.amount <= 0:
            continue
        db.add(
            Expense(
                shop_id=user.shop_id,
                expense_date=body.sale_date,
                category=expense.category,
                amount=f2(expense.amount),
                notes=expense.notes.strip(),
            )
        )
    db.flush()
    recompute_shop(db, user.shop_id)
    db.commit()
    return _day_payload(db, user.shop_id, body.sale_date)


@router.get("/month")
def month(
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    as_of: date | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    day = as_of or today_ist()
    return month_ledger(db, user.shop_id, year, month, as_of=day)


@router.get("/export")
def export_csv(
    view: str = Query("summary", pattern="^(summary|lines)$"),
    start: date | None = None,
    end: date | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today = today_ist()
    finish = end or today
    begin = start or finish.replace(day=1)
    if begin > finish:
        raise HTTPException(status_code=400, detail="Start date is after end date")
    if view == "lines":
        text = _lines_csv(db, user.shop_id, begin, finish)
        filename = "spicebooks-sale-lines.csv"
    else:
        text = _summary_csv(db, user.shop_id, begin, finish)
        filename = "spicebooks-daily-summary.csv"
    return Response(
        content="\ufeff" + text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _day_payload(db: Session, shop_id: int, day: date) -> dict:
    from app.services.metrics import day_pnl

    lines = (
        db.query(SaleLine)
        .options(joinedload(SaleLine.menu_item))
        .filter(SaleLine.shop_id == shop_id, SaleLine.sale_date == day)
        .all()
    )
    expenses = db.query(Expense).filter(Expense.shop_id == shop_id, Expense.expense_date == day).all()
    suggested: list[dict] = []
    note = ""
    if not expenses:
        previous = (
            db.query(Expense)
            .filter(Expense.shop_id == shop_id, Expense.expense_date < day, Expense.category.in_(("staff", "rent")))
            .order_by(Expense.expense_date.desc())
            .first()
        )
        if previous:
            earlier = (
                db.query(Expense)
                .filter(
                    Expense.shop_id == shop_id,
                    Expense.expense_date == previous.expense_date,
                    Expense.category.in_(("staff", "rent")),
                )
                .all()
            )
            suggested = [
                {"category": row.category, "amount": float(row.amount or 0), "notes": row.notes}
                for row in earlier
            ]
            note = "Staff and rent are copied from the last day you saved them. Electricity and misc are left blank."
    return {
        "sale_date": day.isoformat(),
        "lines": [
            {
                "menu_item_id": row.menu_item_id,
                "menu_item_name": row.menu_item.name if row.menu_item else "",
                "channel": row.channel,
                "plates": row.plates,
                "unit_price": float(row.unit_price or 0),
                "unit_prep_cost": float(row.unit_prep_cost or 0),
            }
            for row in lines
        ],
        "expenses": [
            {"category": row.category, "amount": float(row.amount or 0), "notes": row.notes} for row in expenses
        ],
        "suggested_expenses": suggested,
        "suggestion_note": note,
        "pnl": day_pnl(db, shop_id, day),
        "expense_categories": list(EXPENSE_CATEGORIES),
    }


def _summary_csv(db: Session, shop_id: int, start: date, end: date) -> str:
    points = series(db, shop_id, end, days=(end - start).days + 1)
    # series ends on `end` and walks backward `days` points, which matches start when called this way.
    wanted = [point for point in points if start.isoformat() <= point["date"] <= end.isoformat()]
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "date",
            "turnover",
            "food_prep_cost",
            "operating_expenses",
            "raw_material_spend",
            "net_profit",
            "net_margin_pct",
            "plates",
            "top_dish",
        ]
    )
    for point in wanted:
        top = point["top_dish"]["name"] if point["top_dish"] else ""
        writer.writerow(
            [
                point["date"],
                point["turnover"],
                point["prep_cost"],
                point["operating_expenses"],
                point["raw_material_spend"],
                point["net_profit"],
                point["net_margin_pct"],
                point["plates"],
                top,
            ]
        )
    return buffer.getvalue()


def _lines_csv(db: Session, shop_id: int, start: date, end: date) -> str:
    rows = (
        db.query(SaleLine)
        .options(joinedload(SaleLine.menu_item))
        .filter(SaleLine.shop_id == shop_id, SaleLine.sale_date >= start, SaleLine.sale_date <= end)
        .order_by(SaleLine.sale_date, SaleLine.menu_item_id, SaleLine.channel)
        .all()
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["date", "dish", "channel", "plates", "unit_price", "unit_prep_cost", "line_turnover", "line_prep_cost"]
    )
    for row in rows:
        turnover = f2(float(row.plates) * float(row.unit_price or 0))
        prep = f2(float(row.plates) * float(row.unit_prep_cost or 0))
        writer.writerow(
            [
                row.sale_date.isoformat(),
                row.menu_item.name if row.menu_item else "",
                row.channel,
                row.plates,
                float(row.unit_price or 0),
                float(row.unit_prep_cost or 0),
                turnover,
                prep,
            ]
        )
    return buffer.getvalue()
