-- Operational tables that sit beside the spatial layers.
-- The server runs this on the GeoPackage; the hosted demo runs the same file in the browser.
CREATE TABLE IF NOT EXISTS asset_history (
  id INTEGER PRIMARY KEY,
  asset_id TEXT NOT NULL,
  action TEXT NOT NULL CHECK (action IN ('created', 'updated', 'deleted')),
  before_json TEXT,
  after_json TEXT,
  changed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE TABLE IF NOT EXISTS import_run (
  id INTEGER PRIMARY KEY,
  source_system TEXT NOT NULL,
  created INTEGER NOT NULL,
  updated INTEGER NOT NULL,
  unchanged INTEGER NOT NULL,
  rejected INTEGER NOT NULL,
  ran_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS assets_asset_id ON assets (asset_id);
CREATE INDEX IF NOT EXISTS assets_district ON assets (district_id);
CREATE INDEX IF NOT EXISTS grid_district ON grid (district_id);

CREATE TRIGGER IF NOT EXISTS assets_created AFTER INSERT ON assets BEGIN
  INSERT INTO asset_history (asset_id, action, after_json) VALUES (NEW.asset_id, 'created',
    json_object('name', NEW.name, 'category', NEW.category, 'condition', NEW.condition,
      'value_ghs', NEW.value_ghs, 'department', NEW.department, 'lon', ST_X(NEW.geom), 'lat', ST_Y(NEW.geom)));
END;
CREATE TRIGGER IF NOT EXISTS assets_updated AFTER UPDATE OF name, category, condition, value_ghs, department, geom ON assets BEGIN
  INSERT INTO asset_history (asset_id, action, before_json, after_json) VALUES (NEW.asset_id, 'updated',
    json_object('name', OLD.name, 'category', OLD.category, 'condition', OLD.condition,
      'value_ghs', OLD.value_ghs, 'department', OLD.department, 'lon', ST_X(OLD.geom), 'lat', ST_Y(OLD.geom)),
    json_object('name', NEW.name, 'category', NEW.category, 'condition', NEW.condition,
      'value_ghs', NEW.value_ghs, 'department', NEW.department, 'lon', ST_X(NEW.geom), 'lat', ST_Y(NEW.geom)));
END;
CREATE TRIGGER IF NOT EXISTS assets_deleted AFTER DELETE ON assets BEGIN
  INSERT INTO asset_history (asset_id, action, before_json) VALUES (OLD.asset_id, 'deleted',
    json_object('name', OLD.name, 'category', OLD.category, 'condition', OLD.condition,
      'value_ghs', OLD.value_ghs, 'department', OLD.department, 'lon', ST_X(OLD.geom), 'lat', ST_Y(OLD.geom)));
END;
