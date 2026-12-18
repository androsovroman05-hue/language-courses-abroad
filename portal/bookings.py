"""Бронирование, согласование, отмена и журнал. Запись проходит в одной транзакции."""

import csv
import secrets
from io import StringIO

from . import catalog
from .database import now
from .validation import Problem, choice, field, positive

STATUS = {
    "pending": "На рассмотрении",
    "confirmed": "Подтверждена",
    "declined": "Отклонена",
    "cancelled": "Отменена",
}
QUERY = """SELECT b.*,u.name,u.email,c.id AS course_id,c.title,c.school,c.location,c.language,
 c.weeks,c.lessons,c.level,c.price,g.start FROM bookings b
 JOIN users u ON u.id=b.user_id JOIN groups g ON g.id=b.group_id JOIN courses c ON c.id=g.course_id"""


def enrich(row):
    info = dict(row)
    info["city"], info["country"] = catalog.LOCATIONS[info["location"]]
    info["end"] = catalog.end_date(info["start"], info["weeks"])
    return info


def listing(db, user):
    if user["role"] == "manager":
        rows = db.execute(QUERY + " ORDER BY b.id DESC")
    else:
        rows = db.execute(QUERY + " WHERE b.user_id=? ORDER BY b.id DESC", (user["id"],))
    return [enrich(r) for r in rows]


def detail(db, user, bid):
    row = db.execute(QUERY + " WHERE b.id=?", (bid,)).fetchone()
    if not row or user["role"] == "student" and row["user_id"] != user["id"]:
        raise Problem(404, "Бронь не найдена.")
    info = enrich(row)
    info["history"] = [
        dict(x)
        for x in db.execute(
            """SELECT e.status,e.comment,e.created,u.role
        FROM events e JOIN users u ON u.id=e.actor_id WHERE e.booking_id=? ORDER BY e.id""",
            (bid,),
        )
    ]
    return info


def event(db, user, bid, status, comment=""):
    db.execute(
        "INSERT INTO events(booking_id,actor_id,status,comment,created) VALUES(?,?,?,?,?)",
        (bid, user["id"], status, comment, now()),
    )


def reserve(db, user, data):
    catalog.require(user, "student")
    if set(data) - {"group_id", "seats", "version", "note"}:
        raise Problem(422, "Проверьте поля заявки. Цену и статус назначает сервер.")
    gid = data.get("group_id")
    if not positive(gid):
        raise Problem(422, "Выберите дату начала.")
    seats = catalog.number(data.get("seats", 1), "Количество мест", 4)
    note = field(data, "note", "Комментарий", 500, required=False)
    # BEGIN IMMEDIATE уже получен в database.transaction до чтения остатка.
    g = db.execute("SELECT * FROM availability WHERE id=?", (gid,)).fetchone()
    if not g:
        raise Problem(404, "Группа не найдена. Обновите каталог.")
    c = catalog.get_course(db, g["course_id"])
    if c["archived"] or g["start"] <= catalog.today().isoformat():
        raise Problem(409, "Набор в эту группу закрыт.")
    if not positive(data.get("version")) or c["version"] != data["version"]:
        raise Problem(409, "Условия курса изменились. Обновите каталог и проверьте цену.")
    if seats > g["free"]:
        raise Problem(409, f"Недостаточно мест. Сейчас свободно {g['free']}.")
    end = catalog.end_date(g["start"], c["weeks"])
    existing = db.execute(
        """SELECT g.id,g.start,c.weeks FROM bookings b
        JOIN groups g ON g.id=b.group_id JOIN courses c ON c.id=g.course_id
        WHERE b.user_id=? AND b.status IN ('pending','confirmed') AND g.start<=?""",
        (user["id"], end),
    )
    for other in existing:
        if other["id"] == gid:
            raise Problem(409, "У вас уже есть бронь в этой группе.")
        if g["start"] <= catalog.end_date(other["start"], other["weeks"]):
            raise Problem(409, "Даты пересекаются с другой вашей бронью. Выберите другой набор.")
    total = seats * c["price"]
    code = "LP-" + secrets.token_hex(5).upper()
    bid = db.execute(
        """INSERT INTO bookings(code,user_id,group_id,seats,total,status,note,created)
        VALUES(?,?,?,?,?,'pending',?,?)""",
        (code, user["id"], gid, seats, total, note, now()),
    ).lastrowid
    event(db, user, bid, "pending", note)
    return detail(db, user, bid)


def decide(db, user, bid, data):
    current = detail(db, user, bid)
    if set(data) - {"status", "comment"}:
        raise Problem(422, "Разрешены только статус и комментарий.")
    target = choice(data.get("status"), ("confirmed", "declined", "cancelled"), "Статус")
    if target == "cancelled":
        catalog.require(user, "student")
        allowed = ("pending", "confirmed")
    else:
        catalog.require(user, "manager")
        allowed = ("pending",)
    if current["status"] not in allowed:
        raise Problem(409, "Бронь уже изменилась. Обновите список.")
    if current["start"] <= catalog.today().isoformat() and target != "declined":
        raise Problem(409, "Обучение уже началось.")
    comment = field(data, "comment", "Комментарий", 500, required=target == "declined")
    db.execute("UPDATE bookings SET status=? WHERE id=?", (target, bid))
    event(db, user, bid, target, comment)
    return detail(db, user, bid)


def export_csv(db, user):
    out = StringIO()
    writer = csv.writer(out, delimiter=";")
    writer.writerow(
        [
            "Код",
            "Студент",
            "Почта",
            "Курс",
            "Город",
            "Школа",
            "Начало",
            "Окончание",
            "Мест",
            "Сумма EUR",
            "Статус",
        ]
    )
    for b in listing(db, user):
        cells = [
            b[k]
            for k in (
                "code",
                "name",
                "email",
                "title",
                "city",
                "school",
                "start",
                "end",
                "seats",
                "total",
            )
        ]
        writer.writerow(
            [
                ("'" + str(v)) if str(v).lstrip().startswith(("=", "+", "-", "@")) else v
                for v in cells
            ]
            + [STATUS[b["status"]]]
        )
    return out.getvalue().encode("utf-8-sig")
