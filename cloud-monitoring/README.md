# Cloud monitoring

Flask demo from the Coddcore journal post [Building a Cloud Monitoring Application](https://coddcore.com/blog/cloud-monitoring-flask-docker-azure). It reports CPU, memory, and disk usage for the machine that runs the app.

The Azure URL `https://danielobare-cloud-monitoring.azurewebsites.net` no longer answers. The public page on GitHub Pages shows a live dashboard in the browser. Run this Flask app when you want the host's own metrics.

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:8080
