Uruchomienie aplikacji lokalnie:
1. Tworzenie i bazy danych i kont dostępu:
   psql -U postgres -h localhost -p 5432
   CREATE DATABASE app_db;
--Konto zarządzania bd, służy tylko do ręcznego tworzenia bd
   CREATE ROLE app_admin
     WITH LOGIN
     PASSWORD 'HASLO_ADMINISTRACYJNE';
--Konto wykorzystywane przez aplikację
  CREATE ROLE app_app
    WITH LOGIN
    PASSWORD 'HASLO_APLIKACJI';
--Nadawanie uprawnień do bazy administratorowi
  ALTER DATABASE app_db OWNER TO app_admin;
  ALTER SCHEMA public OWNER TO app_admin;
--Importowanie schematu bazy
psql -U app_admin -h localhost -p 5432 -d app_db -f schema.sql
2. Nadawanie kontu app_app minimalnych uprawnień
--Kasowanie domyślnych uprawnień
   psql -U postgres -h localhost -d app_db
   REVOKE ALL ON DATABASE app_db FROM PUBLIC;
   REVOKE ALL ON SCHEMA public FROM PUBLIC;
   GRANT CONNECT ON DATABASE app_db TO app_app;
--Nadawanie minimalnych uprawnień
  GRANT CONNECT ON DATABASE app_db TO app_app;
  GRANT USAGE ON SCHEMA public TO app_app;
  GRANT SELECT, INSERT, UPDATE, DELETE
    ON ALL TABLES IN SCHEMA public
    TO app_app;
  GRANT USAGE, SELECT
    ON ALL SEQUENCES IN SCHEMA public
    TO app_app;
  GRANT USAGE, SELECT
    ON SEQUENCE users_id_seq
    TO app_app;
3. Konfiguracja .env
   Dodać:
   DATABASE=postgresql://app_app:HASLO_APLIKACJI@localhost:5432/app_db
   
   python -c "import secrets; print(secrets.token_urlsafe(48))" #umieścić wynik niżej - klucz do walidacji sesji po stronie serwera
   SECRET_KEY=[umieścić wynik tutaj]
   COOKIE_SECURE=0 #wersja bez https
   MAX_UPLOAD_MB=5
   
4. załadować requirements.txt
5. uruchomić app.py
