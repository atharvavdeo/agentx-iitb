CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,          -- server time (UTC)
  sid TEXT NOT NULL,         -- one random id per page visit
  seq INTEGER,               -- order within the visit
  t_client INTEGER,          -- ms since page load
  kind TEXT NOT NULL,        -- open | type | accept | submit | error
  text TEXT,                 -- what was in the box
  ghost TEXT,                -- completion shown inline
  product_id TEXT,           -- suggestion shown
  title TEXT,
  locked INTEGER,            -- 1 if the agent had committed early
  commit_at INTEGER,         -- word index of the commit
  words INTEGER,
  ms REAL,                   -- agent time for this keystroke, in the visitor's browser
  device TEXT, lang TEXT, country TEXT,
  found INTEGER,             -- 1 if a product was shown
  unknown TEXT               -- words the agent could not place (things we may not stock)
);
CREATE INDEX IF NOT EXISTS idx_events_sid ON events(sid);
CREATE INDEX IF NOT EXISTS idx_events_kind ON events(kind);

-- example searches written by a visitor's own AI from the copy-prompt (invented, scrubbed)
CREATE TABLE IF NOT EXISTS contributions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  batch TEXT NOT NULL,       -- one random id per submission
  source TEXT,               -- api (the AI sent it) | paste (pasted on the site)
  model TEXT,                -- self-reported, e.g. "gpt-5", may be empty
  region TEXT,               -- self-reported, e.g. "Pune", may be empty
  lang TEXT, kind TEXT,      -- self-reported labels
  text TEXT NOT NULL,
  country TEXT
);
CREATE INDEX IF NOT EXISTS idx_contrib_batch ON contributions(batch);
CREATE INDEX IF NOT EXISTS idx_contrib_ts ON contributions(ts);

-- visitors asking us to delete something they typed; contact is optional and only used to reply
CREATE TABLE IF NOT EXISTS removal_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  text TEXT NOT NULL,        -- what they typed (to find and delete)
  when_hint TEXT,            -- roughly when
  contact TEXT,              -- optional, deleted once the request is handled
  status TEXT NOT NULL DEFAULT 'open'
);
