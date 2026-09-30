BEGIN;

CREATE TABLE IF NOT EXISTS notifications (
  notification_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  alert_id UUID NOT NULL REFERENCES security_alerts(alert_id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  read_at TIMESTAMPTZ,
  CONSTRAINT uq_notifications_user_alert UNIQUE(user_id, alert_id)
);
CREATE INDEX IF NOT EXISTS ix_notifications_user_created ON notifications(user_id, created_at DESC);

INSERT INTO schema_migrations(version)
VALUES ('002_notifications')
ON CONFLICT(version) DO NOTHING;

COMMIT;
