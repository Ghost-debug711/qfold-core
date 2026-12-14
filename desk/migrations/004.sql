CREATE TABLE IF NOT EXISTS post_options(post INTEGER PRIMARY KEY, settings TEXT NOT NULL);
BEGIN IMMEDIATE;
DROP TRIGGER IF EXISTS notice_job;
CREATE TRIGGER IF NOT EXISTS notice_job AFTER UPDATE OF state ON jobs
 WHEN NEW.state!=OLD.state AND NEW.state IN ('published','manual','failed','review','reconnect')
 BEGIN
 INSERT INTO notices(kind,detail) VALUES (
 CASE NEW.state WHEN 'manual' THEN 'manual' WHEN 'published' THEN 'published' ELSE 'attention' END,
 '#'||NEW.post||' · '||CASE NEW.p WHEN 'sub' THEN 'Substack' WHEN 'med' THEN 'Medium' WHEN 'red' THEN 'Reddit' WHEN 'ig' THEN 'Instagram' WHEN 'threads' THEN 'Threads' WHEN 'tt' THEN 'TikTok' WHEN 'yt' THEN 'YouTube' WHEN 'fb' THEN 'Facebook' WHEN 'li' THEN 'LinkedIn' WHEN 'pin' THEN 'Pinterest' WHEN 'tg' THEN 'Telegram' ELSE 'X' END
 ||' · '||CASE NEW.state WHEN 'manual' THEN CASE WHEN NEW.p='tt' THEN 'Ready to post in TikTok' ELSE 'Ready for manual posting' END ELSE NEW.state END);
 END;
COMMIT;
CREATE TABLE IF NOT EXISTS alert_cursor(owner INTEGER PRIMARY KEY CHECK(owner=1),last_id INTEGER NOT NULL);
