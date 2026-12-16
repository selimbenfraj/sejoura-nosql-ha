-- Keyspace is created by app/storage.py with appropriate RF for the selected topology.
CREATE TABLE IF NOT EXISTS users (
  user_id uuid PRIMARY KEY, email text, name text, phone text, password_hash text
);
CREATE TABLE IF NOT EXISTS users_by_email (
  email text PRIMARY KEY, user_id uuid
);
CREATE TABLE IF NOT EXISTS properties (
  property_id text PRIMARY KEY, title text, description text, city text, country text,
  price_cents int, rooms int, guests int, amenities list<text>, images list<text>
);
CREATE TABLE IF NOT EXISTS catalog_by_bucket (
  bucket int, price_cents int, property_id text, PRIMARY KEY (bucket, price_cents, property_id)
);
CREATE TABLE IF NOT EXISTS properties_by_country (
  country text, price_cents int, property_id text, PRIMARY KEY (country, price_cents, property_id)
);
CREATE TABLE IF NOT EXISTS properties_by_location (
  country text, city text, price_cents int, property_id text,
  PRIMARY KEY ((country, city), price_cents, property_id)
);
CREATE TABLE IF NOT EXISTS reservations (
  reservation_id uuid PRIMARY KEY, user_id uuid, created_at timestamp, status text,
  total_cents int, checkin date, checkout date
);
CREATE TABLE IF NOT EXISTS reservations_by_user (
  user_id uuid, created_at timestamp, reservation_id uuid,
  PRIMARY KEY (user_id, created_at, reservation_id)
) WITH CLUSTERING ORDER BY (created_at DESC, reservation_id ASC);
CREATE TABLE IF NOT EXISTS reservation_lines (
  reservation_id uuid, line_id uuid, property_id text, title text,
  checkin date, checkout date, nightly_cents int, nights int, service_cents int, total_cents int,
  PRIMARY KEY (reservation_id, line_id)
);
-- One property partition, ordered occupied dates. Missing row = available.
-- The API bounds stays to 30 nights and a 365-day booking horizon.
CREATE TABLE IF NOT EXISTS availability_by_property (
  property_id text, stay_date date, reservation_id uuid,
  PRIMARY KEY (property_id, stay_date)
) WITH CLUSTERING ORDER BY (stay_date ASC);
CREATE TABLE IF NOT EXISTS favorites_by_user (
  user_id uuid, property_id text, PRIMARY KEY (user_id, property_id)
);
-- Operational index: recover interrupted reservation sagas without scanning reservations.
-- Eight bounded work buckets; rows are removed immediately after successful completion.
CREATE TABLE IF NOT EXISTS reservation_work (
  bucket int, reservation_id uuid, created_at timestamp,
  PRIMARY KEY (bucket, reservation_id)
);
