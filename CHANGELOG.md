# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed
- Python 3.11 or newer is required: WTForms 3.3 no longer supports 3.10.
- String enums use `enum.StrEnum`.

### Fixed
- On narrow screens the navigation bar wraps instead of overflowing the page.

### Documentation
- README screenshots of the cockpit (desktop and phone), GPS history, users
  and settings pages.

## [1.0.0] - 2026-12-12

### Added
- `Drivetrain` class with explicit motor pin mapping, power validation and
  stop-before-reversing, decoupled from Flask and covered by tests.
- `ConnectionWatchdog`: stops the rover when the cockpit heartbeat is lost,
  with a configurable timeout (0 disables it).
- `GpsTracker`: background NMEA reader based on `pynmea2`, keeping the latest
  fix; GPS simulator for development without the module.
- Rolling GPS history with configurable recording interval and size, and a
  configurable map link.
- JSON API for the cockpit (`/api/drive`, `/api/power`, `/api/heartbeat`)
  protected by login and CSRF token.
- Keyboard driving; the rover also stops on logout and when the cockpit page
  is hidden.
- `flask` commands: `init-db`, `create-admin`, `motors-test`, `gps-monitor`.
- Wiring diagram (`docs/img/connection_schema.svg`) replacing the hand-drawn
  sketch.
- Test suite (pytest) running without hardware thanks to an in-memory GPIO
  stub.
- Tooling: `pyproject.toml`, Ruff (lint and format), pre-commit hooks,
  EditorConfig, GitHub Actions CI and Dependabot.

### Changed
- Package renamed from `flaskr` to `dagurover` and split into modules with a
  single responsibility; application factory wires the hardware services.
- Users, roles and authentication reworked: hashed passwords, CSRF protection,
  safe redirects after login, POST-only logout, guards against removing the
  last administrator.
- Front end upgraded to Bootstrap 5 with plain `fetch` calls instead of jQuery.
- Configuration through environment variables (`SECRET_KEY`, `DATABASE_URL`,
  `GPS_PORT`); runtime settings edited in the browser.
- GPS setup instructions updated for current Raspberry Pi OS releases.

### Removed
- Hardware test scripts (`gps_hw_test.py`, `motors_hw_test.py`), replaced by
  the `gps-monitor` and `motors-test` commands.
- `requirements.txt` and `init-db.py`, replaced by `pyproject.toml` and
  `flask init-db`.

## [0.1.0] - 2021-09-25

First version: Flask port of RaspiDaguRover with users, camera stream and GPS
data.

[Unreleased]: https://github.com/francoparodi/DaguRoverPi/compare/v1.0.0...develop
[1.0.0]: https://github.com/francoparodi/DaguRoverPi/compare/v0.1.0...v1.0.0
[0.1.0]: https://github.com/francoparodi/DaguRoverPi/releases/tag/v0.1.0
