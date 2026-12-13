# DaguRoverPi

[![CI](https://github.com/francoparodi/DaguRoverPi/actions/workflows/ci.yml/badge.svg)](https://github.com/francoparodi/DaguRoverPi/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Drive a Raspberry Pi rover from the browser, watching its camera and tracking
its GPS position.

DaguRoverPi is the Python/Flask rewrite of my earlier Java/JSF project
[RaspiDaguRover](https://github.com/francoparodi/RaspiDaguRover), adding user
management and GPS tracking.

![Dagu rover](docs/img/dagu_rover_main.jpg)

![Demo](docs/img/demo.gif)

## Screenshots

| Cockpit | Cockpit on a phone |
| --- | --- |
| ![Cockpit](docs/img/screenshot_cockpit.png) | ![Cockpit on a phone](docs/img/screenshot_cockpit_mobile.png) |

| GPS history | Users |
| --- | --- |
| ![GPS history](docs/img/screenshot_gps_history.png) | ![Users](docs/img/screenshot_users.png) |

![Settings](docs/img/screenshot_settings.png)

The screenshots come from the simulated mode described below (no camera, GPS
simulator); the animation above is the rover on real hardware.

## Features

- **Cockpit**: drive with on-screen buttons or the arrow keys, set the motor
  power, watch the live camera stream and the current GPS position.
- **Fail-safe**: the browser sends a heartbeat every few seconds; if it stops
  (Wi-Fi lost, tab closed, laptop asleep) the rover stops by itself. Logging
  out or hiding the page also stops it.
- **GPS tracking**: positions are read from a u-blox NEO-6M module, recorded at
  a configurable interval in a rolling history, and linked to a map.
- **Users and roles**: administrators manage users and settings; pilots can
  only drive. Passwords are hashed, every form is CSRF-protected.
- **Runs anywhere**: without a Raspberry Pi the GPIO layer is replaced by an
  in-memory stub and the GPS by a simulator, so the whole application can be
  developed and tested on a laptop.

## Architecture

```text
dagurover/
├── __init__.py    application factory: wires drivetrain, watchdog and GPS tracker
├── drivetrain.py  skid-steer motor control over RPi.GPIO (thread-safe)
├── watchdog.py    stops the rover when the cockpit heartbeat is lost
├── gps.py         NMEA parsing, background reader, GPS simulator
├── cockpit.py     cockpit page and JSON API (/api/drive, /api/power, /api/heartbeat)
├── admin.py       settings and GPS history pages
├── auth.py        login / logout
├── users.py       user management (administrators only)
├── models.py      SQLAlchemy models: User, Settings, GpsRecord
├── forms.py       WTForms forms
├── cli.py         flask commands: init-db, create-admin, motors-test, gps-monitor
├── hardware.py    imports RPi.GPIO, or the in-memory stub off the Pi
└── static/js/cockpit.js  browser side: commands, heartbeat, status rendering
```

The hardware classes (`Drivetrain`, `ConnectionWatchdog`, `GpsTracker`) do not
depend on Flask, so they are unit-tested in isolation; the web layer only
translates HTTP requests into calls on them.

## Hardware

| Part | Notes |
| --- | --- |
| [Pololu Dagu Rover 5](https://www.pololu.com/) chassis | 4 DC motors |
| Dagu 4-channel motor controller | one DIR line per motor, PWM shared by each side |
| Raspberry Pi 3 Model B | |
| Raspberry Pi Camera v2.1 + case | streamed by [Motion](https://motion-project.github.io/) |
| u-blox NEO-6M GPS module | on the Pi UART |
| JQC-3FF-S-Z relay module + front lamp (3 × AAA) | wired, not yet driven by the software |
| 10000 mAh power bank | powers the Raspberry Pi |
| 7.4 V 5000 mAh LiPo battery | powers the motors |
| Two power switches, a food container as the body | |

### Wiring

![Wiring diagram](docs/img/connection_schema.svg)

The pins are defined in `MotorPins` (`dagurover/drivetrain.py`) and can be
changed through `MOTOR_PINS` in the configuration.

<details>
<summary>Photos of the parts and of the assembled rover</summary>

| | |
| --- | --- |
| ![Chassis](docs/img/pololu_dagu_rover.jpg) | ![Motor controller](docs/img/4ch_motor_controller.jpg) |
| ![Raspberry Pi 3](docs/img/raspberry_pi_3_B.jpg) | ![Camera](docs/img/raspberry_pi_camera_v21.jpeg) |
| ![Camera case](docs/img/raspberry_pi_camera_case.jpg) | ![GPS module](docs/img/gps_module.jpg) |
| ![Relay](docs/img/raspberry_pi_relay.jpg) | ![Front lamp](docs/img/frontal_lamp.jpg) |
| ![Power bank](docs/img/raspberry_pi_supply_battery.jpg) | ![LiPo battery](docs/img/motors_supply_battery.jpg) |
| ![Raspberry switch](docs/img/raspberry_switch.jpg) | ![Motors switch](docs/img/motors_switch.jpg) |
| ![Body](docs/img/food_tapperware.jpg) | ![Lamp](docs/img/lamp.jpg) |
| ![Lamp mounted](docs/img/lamp_tapperware.jpg) | ![Top view](docs/img/top.jpg) |

</details>

## Getting started

Requirements: Python 3.11 or newer.

```sh
git clone https://github.com/francoparodi/DaguRoverPi.git
cd DaguRoverPi
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"          # on the Raspberry Pi: pip install -e ".[pi]"

flask --app dagurover init-db --demo
flask --app dagurover run --debug
```

Open <http://127.0.0.1:5000> and log in as `admin` / `admin123` (administrator)
or `user` / `user1234` (pilot). Off the Pi the motors are simulated and the
GPS reports a position wandering around a fixed point.

For a real deployment create your own administrator instead of the demo
accounts:

```sh
flask --app dagurover init-db
flask --app dagurover create-admin
```

### Configuration

| Environment variable | Default | Description |
| --- | --- | --- |
| `SECRET_KEY` | random at every start | session signing key; set it to keep sessions across restarts |
| `DATABASE_URL` | `sqlite:///dagurover.db` | SQLAlchemy URL; relative SQLite paths live in `instance/` |
| `GPS_PORT` | `/dev/serial0` | serial port of the GPS module, or `simulate` |

Camera URL, heartbeat interval, connection timeout, GPS recording interval,
history size and map link are edited at runtime in **Settings**.

### Running on the Raspberry Pi

```sh
gunicorn -w 1 --threads 8 -b 0.0.0.0:8000 wsgi:app
```

Use a single worker: the drivetrain, watchdog and GPS reader live in the
process and own the GPIO pins and the serial port.

Hardware checks:

```sh
flask --app dagurover motors-test --power 30   # runs every movement for 2 s
flask --app dagurover gps-monitor --count 10   # prints the next 10 fixes
```

### Camera (Motion)

```sh
sudo apt install motion
sudo cp docs/motion.conf /etc/motion/motion.conf   # sample configuration, review it
sudo systemctl enable --now motion
```

Then set the stream URL, for example `http://<rover-address>:8081`, in
**Settings**.

### GPS module

The NEO-6M sends NMEA sentences on the Pi UART at 9600 baud. Enable the
serial hardware and disable the serial login console:

```sh
sudo raspi-config   # Interface Options → Serial Port:
                    #   login shell over serial: No, serial port hardware: Yes
```

On a Raspberry Pi 3 the full UART is used by Bluetooth; to give it back to the
GPIO header add this line to `/boot/firmware/config.txt` (`/boot/config.txt`
on older releases) and reboot:

```text
dtoverlay=disable-bt
```

Check the module with `cat /dev/serial0` (or `flask --app dagurover gps-monitor`)
once its LED starts blinking: the first fix outdoors can take a few minutes.

## Development

```sh
pip install -e ".[dev]"
pre-commit install
pytest --cov            # tests with coverage
pre-commit run --all-files   # Ruff lint and format, file hygiene checks
```

The tests run without hardware: GPIO is replaced by `dagurover/gpio_stub.py`
and the GPS by recorded and simulated NMEA sentences. CI runs the same checks
on Python 3.11–3.13.

## Roadmap

- [ ] Switch the front lamp from the cockpit (relay already wired on BCM 25).
- [ ] Infrared sensors to stop before obstacles.
- [ ] Single LiPo battery for motors and Raspberry Pi through a 5 V regulator.
- [ ] Night-vision camera.

## License

[MIT](LICENSE) © Franco Parodi
