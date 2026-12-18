CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password TEXT, role TEXT NOT NULL CHECK(role IN ('student','manager'))
);
CREATE TABLE IF NOT EXISTS sessions (
    digest TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT, location TEXT NOT NULL, language TEXT NOT NULL,
    school TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL,
    level TEXT NOT NULL, weeks INTEGER NOT NULL CHECK(weeks BETWEEN 1 AND 52),
    lessons INTEGER NOT NULL CHECK(lessons BETWEEN 1 AND 60),
    price INTEGER NOT NULL CHECK(price>0),
    archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1)),
    version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS groups (
    id INTEGER PRIMARY KEY AUTOINCREMENT, course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    start TEXT NOT NULL, capacity INTEGER NOT NULL CHECK(capacity BETWEEN 1 AND 100),
    UNIQUE(course_id, start)
);
CREATE TABLE IF NOT EXISTS favorites (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, course_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL REFERENCES users(id),
    group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    seats INTEGER NOT NULL CHECK(seats BETWEEN 1 AND 4),
    total INTEGER NOT NULL CHECK(total>0),
    status TEXT NOT NULL CHECK(status IN ('pending','confirmed','cancelled','declined')),
    note TEXT NOT NULL DEFAULT '', created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
    actor_id INTEGER NOT NULL REFERENCES users(id),
    status TEXT NOT NULL, comment TEXT NOT NULL, created TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_booking ON bookings(user_id, group_id)
    WHERE status IN ('pending','confirmed');
CREATE INDEX IF NOT EXISTS by_group ON bookings(group_id,status);
CREATE INDEX IF NOT EXISTS by_account ON bookings(user_id,id);
CREATE INDEX IF NOT EXISTS history ON events(booking_id,id);
-- Свободные места вычисляются по фактическим заявкам. Отмена освобождает их сразу.
CREATE VIEW IF NOT EXISTS availability AS
SELECT g.id, g.course_id, g.start, g.capacity,
       g.capacity - COALESCE(SUM(b.seats),0) AS free
FROM groups g LEFT JOIN bookings b
 ON b.group_id=g.id AND b.status IN ('pending','confirmed')
GROUP BY g.id;
