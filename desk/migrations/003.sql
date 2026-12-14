CREATE TABLE IF NOT EXISTS studio (owner INTEGER PRIMARY KEY CHECK(owner=1),prefs TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS discussion (
 id INTEGER PRIMARY KEY, p TEXT NOT NULL, uid TEXT NOT NULL, origin_id TEXT NOT NULL,
 remote TEXT NOT NULL, parent TEXT NOT NULL, author TEXT NOT NULL, body TEXT NOT NULL,
 stamp INTEGER NOT NULL, mine INTEGER DEFAULT 0, done INTEGER DEFAULT 0, subject TEXT NOT NULL,
 UNIQUE(p,uid,remote));
CREATE TABLE IF NOT EXISTS responses (
 id INTEGER PRIMARY KEY, comment INTEGER UNIQUE NOT NULL REFERENCES discussion(id),
 body TEXT NOT NULL, state TEXT NOT NULL, container TEXT, remote TEXT,
 due INTEGER NOT NULL, lease INTEGER DEFAULT 0, attempts INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS watch (
 p TEXT PRIMARY KEY, due INTEGER NOT NULL, note TEXT NOT NULL, checked INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS notices (
 id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, detail TEXT NOT NULL, stamp INTEGER DEFAULT (unixepoch()));
CREATE TRIGGER IF NOT EXISTS notice_job AFTER UPDATE OF state ON jobs
 WHEN NEW.state!=OLD.state AND NEW.state IN ('published','manual','failed','review','reconnect')
 BEGIN
 INSERT INTO notices(kind,detail) VALUES (
 CASE NEW.state WHEN 'manual' THEN 'manual' WHEN 'published' THEN 'published' ELSE 'attention' END,
 '#'||NEW.post||' · '||CASE NEW.p WHEN 'ig' THEN 'Instagram' WHEN 'threads' THEN 'Threads' WHEN 'tt' THEN 'TikTok' ELSE 'X' END
 ||' · '||CASE NEW.state WHEN 'manual' THEN 'Ready to post in TikTok' ELSE NEW.state END);
 END;
CREATE TRIGGER IF NOT EXISTS notice_agent AFTER INSERT ON agent_actions
 BEGIN INSERT INTO notices(kind,detail) VALUES('agent','Agent '||CASE NEW.action WHEN 'schedule' THEN 'scheduled' ELSE 'created' END||' #'||NEW.post); END;
CREATE TRIGGER IF NOT EXISTS notice_reply AFTER INSERT ON discussion WHEN NEW.mine=0
 BEGIN INSERT INTO notices(kind,detail) VALUES('comments','New comment from @'||NEW.author); END;
