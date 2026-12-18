"""Каталог, наборы в группы и справочники."""

from datetime import date, datetime, timedelta, timezone

from .validation import Problem, choice, field, positive

# Ключ пункта назначения также задаёт локальное фото.
LOCATIONS = {
    "london": ("Лондон", "Великобритания"),
    "barcelona": ("Барселона", "Испания"),
    "paris": ("Париж", "Франция"),
    "tokyo": ("Токио", "Япония"),
    "berlin": ("Берлин", "Германия"),
    "rome": ("Рим", "Италия"),
    "seoul": ("Сеул", "Южная Корея"),
    "dublin": ("Дублин", "Ирландия"),
    "nice": ("Ницца", "Франция"),
    "lisbon": ("Лиссабон", "Португалия"),
    "newyork": ("Нью-Йорк", "США"),
    "florence": ("Флоренция", "Италия"),
}
LANGUAGES = [
    "Английский",
    "Испанский",
    "Итальянский",
    "Корейский",
    "Немецкий",
    "Португальский",
    "Французский",
    "Японский",
]
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
MSK = timezone(timedelta(hours=3))


def today():
    return datetime.now(MSK).date()


def end_date(start, weeks):
    return (date.fromisoformat(start) + timedelta(weeks=weeks, days=-1)).isoformat()


def require(user, role):
    if user["role"] != role:
        raise Problem(403, "Недостаточно прав для этого действия.")


def number(n, label, limit):
    if not positive(n) or n > limit:
        raise Problem(422, f"{label} должно быть целым числом от 1 до {limit}.")
    return n


def get_course(db, cid):
    row = db.execute("SELECT * FROM courses WHERE id=?", (cid,)).fetchone()
    if not row:
        raise Problem(404, "Курс не найден.")
    return dict(row)


def dates(db, cid, weeks):
    result = []
    for group in db.execute("SELECT * FROM availability WHERE course_id=? ORDER BY start", (cid,)):
        result.append(dict(group, end=end_date(group["start"], weeks)))
    return result


def detail(db, user, cid):
    item = get_course(db, cid)
    if user["role"] == "student" and item["archived"]:
        raise Problem(404, "Курс не найден.")
    item["city"], item["country"] = LOCATIONS[item["location"]]
    item["groups"] = dates(db, cid, item["weeks"])
    item["favorite"] = (
        db.execute(
            "SELECT 1 FROM favorites WHERE user_id=? AND course_id=?", (user["id"], cid)
        ).fetchone()
        is not None
    )
    item["editable"] = not db.execute(
        "SELECT 1 FROM bookings b JOIN groups g ON g.id=b.group_id WHERE g.course_id=? LIMIT 1",
        (cid,),
    ).fetchone()
    return item


def catalog(db, user, q):
    # Фильтр по месяцу и местам применяется к одной и той же группе.
    def limit(key, default, maximum):
        text = q.get(key, "")
        if not text:
            return default
        if not text.isdecimal() or len(text) > 9:
            raise Problem(422, "Проверьте фильтр " + key + ".")
        return number(int(text), key, maximum)

    max_price = limit("price", 100000, 100000)
    max_weeks = limit("weeks", 52, 52)
    seats = limit("seats", 1, 4)
    start = q.get("month", "")
    if start:
        try:
            if date.fromisoformat(start + "-01").isoformat()[:7] != start:
                raise ValueError()
        except ValueError:
            raise Problem(422, "Нужен месяц в формате ГГГГ-ММ.") from None

    def normal(s):
        return s.casefold().replace("ё", "е").replace("-", " ")

    search = normal(q.get("q", "")).split()
    manager = user["role"] == "manager"
    archived = 1 if manager and q.get("archive") == "1" else 0
    favorites = [
        r[0]
        for r in db.execute(
            "SELECT f.course_id FROM favorites f JOIN courses c ON c.id=f.course_id WHERE user_id=? AND archived=0",
            (user["id"],),
        )
    ]
    courses = []
    day = today().isoformat()
    for row in db.execute(
        "SELECT id FROM courses WHERE archived=? AND weeks<=? AND price<=? ORDER BY id",
        (archived, max_weeks, max_price),
    ):
        c = detail(db, user, row["id"])
        if q.get("favorite") == "1" and not c["favorite"]:
            continue
        if any(q.get(k) and c[k] != q[k] for k in ("country", "language", "level")):
            continue
        words = normal(
            " ".join(c[k] for k in ("title", "language", "city", "country", "school", "location"))
        )
        if not all(token in words for token in search):
            continue
        matching = [
            g
            for g in c["groups"]
            if g["start"] > day and g["start"].startswith(start) and g["free"] >= seats
        ]
        if not matching and not manager:
            continue
        c["next"] = matching[0] if matching else None
        courses.append(c)
    order = choice(
        q.get("sort", "default"), ("default", "price", "expensive", "date", "weeks"), "Сортировка"
    )
    if order == "date":
        courses.sort(key=lambda c: (c["next"] or {}).get("start", "9999"))
    if order in ("price", "expensive", "weeks"):
        courses.sort(
            key=lambda c: c["weeks" if order == "weeks" else "price"], reverse=order == "expensive"
        )
    months = [
        r[0]
        for r in db.execute(
            """SELECT DISTINCT substr(start,1,7) AS month FROM groups g JOIN courses c ON c.id=g.course_id
                     WHERE c.archived=0 AND g.start>? ORDER BY month""",
            (day,),
        )
    ]
    return {"courses": courses, "months": months, "favorites": favorites, "today": day}


def validate_groups(items):
    if not isinstance(items, list) or not 1 <= len(items) <= 12:
        raise Problem(422, "Укажите от 1 до 12 дат начала.")
    seen = set()
    rows = []
    for g in items:
        if not isinstance(g, dict):
            raise Problem(422, "Проверьте данные группы.")
        val = field(g, "start", "Дата начала", 10)
        try:
            dt = date.fromisoformat(val)
            if val != dt.isoformat() or not today() < dt < date(9998, 1, 1):
                raise ValueError()
        except ValueError:
            raise Problem(422, "Дата начала должна быть в будущем.") from None
        if val in seen:
            raise Problem(422, "Даты начала повторяются.")
        seen.add(val)
        rows.append((val, number(g.get("capacity"), "Количество мест", 100)))
    return rows


def save_course(db, user, data, cid=None):
    require(user, "manager")
    current = get_course(db, cid) if cid else {}
    if cid:
        if not positive(data.get("version")) or data["version"] != current["version"]:
            raise Problem(409, "Курс изменился. Обновите список.")
        if "archived" in data:
            if set(data) != {"version", "archived"} or type(data["archived"]) is not bool:
                raise Problem(422, "Для архива нужны версия и признак archived.")
            if (
                data["archived"]
                and db.execute(
                    """SELECT 1 FROM bookings b JOIN groups g ON g.id=b.group_id
             WHERE course_id=? AND status IN ('pending','confirmed') AND g.start>? LIMIT 1""",
                    (cid, today().isoformat()),
                ).fetchone()
            ):
                raise Problem(409, "У курса ещё есть действующие брони.")
            db.execute(
                "UPDATE courses SET archived=?,version=version+1 WHERE id=?",
                (int(data["archived"]), cid),
            )
            return detail(db, user, cid)
        if current["archived"]:
            raise Problem(409, "Сначала восстановите курс.")
        if "add_group" in data:
            if set(data) != {"version", "add_group"}:
                raise Problem(422, "Данные группы ожидаются отдельно.")
            start, capacity = validate_groups([data["add_group"]])[0]
            if db.execute(
                "SELECT 1 FROM groups WHERE course_id=? AND start=?", (cid, start)
            ).fetchone():
                raise Problem(409, "Такая группа уже есть.")
            db.execute(
                "INSERT INTO groups(course_id,start,capacity) VALUES(?,?,?)", (cid, start, capacity)
            )
            db.execute("UPDATE courses SET version=version+1 WHERE id=?", (cid,))
            return detail(db, user, cid)
        if not detail(db, user, cid)["editable"]:
            raise Problem(409, "По курсу уже есть история. Можно добавить новый набор.")
    if set(data) - {
        "version",
        "language",
        "location",
        "school",
        "description",
        "title",
        "level",
        "weeks",
        "lessons",
        "price",
        "groups",
    }:
        raise Problem(422, "Неизвестный параметр курса.")
    info = {**current, **data}
    program = dict(
        location=choice(info.get("location"), LOCATIONS, "Город"),
        language=choice(info.get("language"), LANGUAGES, "Язык"),
        school=field(info, "school", "Школа", 75),
        title=field(info, "title", "Название", 90),
        description=field(info, "description", "Программа", 1500),
        level=choice(info.get("level"), LEVELS, "Уровень"),
        weeks=number(info.get("weeks"), "Число недель", 52),
        lessons=number(info.get("lessons"), "Число уроков", 60),
        price=number(info.get("price"), "Значение цены", 100000),
    )
    if cid:
        db.execute(
            """UPDATE courses SET location=:location,language=:language,title=:title,school=:school,
            description=:description,level=:level,weeks=:weeks,lessons=:lessons,price=:price,version=version+1
            WHERE id=:cid""",
            dict(program, cid=cid),
        )
    else:
        cid = db.execute(
            """INSERT INTO courses(location,language,title,school,description,level,weeks,lessons,price)
        VALUES(:location,:language,:title,:school,:description,:level,:weeks,:lessons,:price)""",
            program,
        ).lastrowid
    if not current or "groups" in data:
        rows = validate_groups(data.get("groups"))
        db.execute("DELETE FROM groups WHERE course_id=?", (cid,))
        db.executemany(
            "INSERT INTO groups(course_id,start,capacity) VALUES(?,?,?)", [(cid, *r) for r in rows]
        )
    return detail(db, user, cid)


def delete(db, user, cid, data):
    require(user, "manager")
    c = get_course(db, cid)
    if (
        not c["archived"]
        or not positive(data.get("version"))
        or data["version"] != c["version"]
        or data.get("confirm") is not True
    ):
        raise Problem(409, "Удаление требует архива, текущей версии и подтверждения.")
    if db.execute(
        """SELECT 1 FROM bookings b JOIN groups g ON g.id=b.group_id WHERE g.course_id=?
            AND b.status IN ('pending','confirmed')""",
        (cid,),
    ).fetchone():
        raise Problem(409, "Сохраните курс с подтверждёнными заявками в архиве.")
    db.execute("DELETE FROM courses WHERE id=?", (cid,))
    return {"deleted": cid}


def favorite(db, user, cid, on):
    require(user, "student")
    if on:
        detail(db, user, cid)
        db.execute("INSERT OR IGNORE INTO favorites VALUES(?,?)", (user["id"], cid))
    else:
        db.execute("DELETE FROM favorites WHERE user_id=? AND course_id=?", (user["id"], cid))
    return {"course_id": cid, "favorite": on}
