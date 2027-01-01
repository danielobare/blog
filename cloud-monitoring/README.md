# Cloud monitoring

Flask demo from the Coddcore journal post [Building a Cloud Monitoring Application](https://coddcore.com/blog/cloud-monitoring-flask-docker-azure).

The Flask app reads metrics from the machine it is running on. It reports host identity, CPU cores and load, memory and swap, disks, disk I/O, network interfaces, connections, sensors, and processes.

The public GitHub Pages page cannot run that collector. It shows the browser and device metrics the visitor’s browser exposes:

https://danielobare.github.io/blog/cloud-monitoring/

```bash
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:8080
