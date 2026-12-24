# Smart City Traffic Monitoring (Group 5)

Real-time Flask dashboard for three simulated intersections. It receives MQTT data
(`group05/#`), stores it in MySQL, draws Matplotlib charts and raises alerts for
high occupancy, long queues and reduced visibility.

> Synthetic classroom data. Not for real traffic control.

## Run locally

```bash
git clone <repository-url>
cd Smart-City-Traffic-Monitoring_Team_project
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
mysql -u root -p < db_init.sql  # in PowerShell run this line in cmd
python app.py
```

Open http://localhost:5000

`python app.py` reads the variables below from the environment or from a `.env` file
in the project folder. The database is used only if `DB_HOST` is set; without it the dashboard
still works from memory.

## Environment variables

| Variable | Meaning | Example |
|---|---|---|
| `MQTT_HOST` | Broker address | `192.0.2.10` |
| `MQTT_PORT` | Broker TCP port | `1883` |
| `MQTT_USERNAME` | Broker user, if required | |
| `MQTT_PASSWORD` | Broker password, if required | |
| `MQTT_TOPIC_PREFIX` | Group topic prefix | `group05` |
| `DB_HOST` | MySQL host | `localhost` |
| `DB_PORT` | MySQL port | `3306` |
| `DB_USER` | MySQL user | `traffic` |
| `DB_PASSWORD` | MySQL password | |
| `DB_NAME` | Database name | `smart_city_traffic` |
| `THRESHOLD_OCCUPANCY_PCT` | Optional alarm threshold (also `THRESHOLD_QUEUE_LENGTH_M`, `THRESHOLD_VISIBILITY_M`) | `80` |

## Example `.env`

Never commit this file. Write values without quotes.

```
MQTT_HOST=192.0.2.10
MQTT_PORT=1883
MQTT_USERNAME=
MQTT_PASSWORD=
MQTT_TOPIC_PREFIX=group05
DB_HOST=localhost
DB_PORT=3306
DB_USER=traffic
DB_PASSWORD=
DB_NAME=smart_city_traffic
```

## Tests

```bash
python -m pytest -v
```

The tests do not need the MQTT broker or MySQL.

## Docker

```bash
docker build -t smart-city-traffic .
docker run -d --name smart-city-traffic -p 5000:5000 --env-file .env smart-city-traffic
```

If MySQL runs on the host machine, set `DB_HOST=host.docker.internal`
(on Linux also add `--add-host=host.docker.internal:host-gateway`).

## Jenkins

The agent needs Git, Python 3 with `venv`, and Docker.

1. New Item → Pipeline → *Pipeline script from SCM* → Git → repository URL,
   branch `*/main`, script path `Jenkinsfile`.
2. For live data: Manage Jenkins → System → Global properties → Environment
   variables → add `APP_ENV_FILE` with the full path to `.env` on that machine.
3. Run **Build Now** once. After that Jenkins polls GitHub and builds new commits.

Stages: checkout, dependencies, syntax check, pytest, Docker build, deploy, HTTP check.
Deploy happens only if all earlier stages pass.
