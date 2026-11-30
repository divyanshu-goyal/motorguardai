# MotorGuard dashboard

The static dashboard in `web/` displays motor status and telemetry. Its
simulation control sends the selected category's representative feature data
to the API; the ESP32 fetches that data, runs the exported decision tree
on-device, and reports the prediction. `NORMAL` is selected by default. This
is a demonstration using recorded feature values, not a live sensor classifier
or a validated motor diagnosis.

## Deploy the page on Vercel

Import the project into Vercel and set the project root directory to this
project folder. `vercel.json` publishes the static files from `web/`; no build
step or frontend secrets are needed. Deploy the Flask API separately to a
service that supports a persistent, single-worker web process. The API keeps
recent readings in memory, so a serverless API deployment or multiple workers
will not share the same live data.

Set these environment variables on the API service:

- `MOTORGUARD_INGEST_TOKEN`: a long, unique token shared with the ESP32.
- `MOTORGUARD_ALLOWED_ORIGINS`: the exact Vercel page origin, such as
  `https://your-project.vercel.app` (comma-separated if using more than one
  origin).

Use the API service's HTTPS URL in the dashboard's **API settings** panel. This
URL is saved only in the browser's local storage. Do not put the ingestion
token in the Vercel page.

## Run the dashboard

Install the Python dependencies and set a long, unique ingestion token:

```powershell
python -m pip install flask pandas scikit-learn joblib
$env:MOTORGUARD_INGEST_TOKEN = "replace-with-a-long-random-token"
python dashboard.py
```

Open `http://localhost:8000`. The page uses that same origin as its API while
running locally. For a Linux API deployment, run the WSGI app with
`gunicorn --workers 1 dashboard:app` behind an HTTPS reverse proxy. Keep the
token private. The API's recent readings are cleared when the server restarts.

## Train a status classifier from the CSV

Train a four-class decision tree for the `NORMAL`, `OVERCURRENT`, `UNBALANCE`,
and `OVERHEAT` labels in `data.csv`:

```powershell
python -m pip install pandas scikit-learn joblib
python train_status_model.py
```

The script uses the sensor measurements (not `time_ms`), selects tree settings
with stratified cross-validation, reports holdout metrics, and saves
`motor_status_tree.joblib`.

## Export and upload the ESP32 demo model

Export the fitted model and its four demo feature vectors, then build/upload
with PlatformIO:

```powershell
python export_status_model.py
platformio run --target upload --upload-port COM3
```

The exporter writes both `include/motor_status_model.h` and
`motor_status_demo.json`. Keep both with the API deployment. Replace `COM3`
with the ESP32's port. Copy `include/secrets.h.example` to
`include/secrets.h`, then set the Wi-Fi credentials, HTTPS API URL ending in
`/api/readings`, matching ingestion token, and trusted root CA certificate.
Choose a category in the dashboard and click **Send to ESP32**. The device
polls for the selected feature data, predicts locally, and posts the result.
It does not read physical sensors. Since the CSV has aggregate features rather
than raw accelerometer axes, the dashboard's vibration chart remains empty in
simulation mode. The legacy binary model header `include/motor_health_model.h`
is not used by this demo firmware.
