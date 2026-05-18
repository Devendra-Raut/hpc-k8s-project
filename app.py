from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse
from kubernetes import client, config
import uuid

app = FastAPI()

config.load_kube_config()
batch_v1 = client.BatchV1Api()

# -------------------------
# UI HOME PAGE
# -------------------------
@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <h2>🚀 HPC Job Dashboard</h2>

    <form action="/submit" method="post">
        <input name="n" type="number" placeholder="Enter number" required />
        <button type="submit">Submit Job</button>
    </form>

    <br>
    <a href="/jobs">View Jobs</a>
    """

# -------------------------
# SUBMIT JOB
# -------------------------
@app.post("/submit")
def submit(n: int = Form(...)):
    job_name = f"hpc-job-{uuid.uuid4().hex[:6]}"

    job = client.V1Job(
        metadata=client.V1ObjectMeta(name=job_name),
        spec=client.V1JobSpec(
            template=client.V1PodTemplateSpec(
                spec=client.V1PodSpec(
                    restart_policy="Never",
                    containers=[
                        client.V1Container(
                            name="worker",
                            image="python:3.9",
                            command=["python", "-c"],
                            args=[f"""
n={n}
s=sum(i*i for i in range(n))
print('JOB RESULT:', s)
"""]
                        )
                    ]
                )
            )
        )
    )

    batch_v1.create_namespaced_job(namespace="default", body=job)

    return {
        "message": "Job submitted",
        "job_name": job_name
    }

# -------------------------
# LIST JOBS + STATUS + OUTPUT
# -------------------------
@app.get("/jobs")
def jobs():
    jobs = batch_v1.list_namespaced_job(namespace="default")

    result = []

    for job in jobs.items:
        name = job.metadata.name

        # get pods for job
        pods = client.CoreV1Api().list_namespaced_pod(
            namespace="default",
            label_selector=f"job-name={name}"
        )

        status = "Unknown"
        output = None

        if pods.items:
            pod_name = pods.items[0].metadata.name
            try:
                logs = client.CoreV1Api().read_namespaced_pod_log(
                    name=pod_name,
                    namespace="default"
                )
                output = logs
                status = "Completed"
            except:
                status = "Running"

        result.append({
            "job": name,
            "status": status,
            "output": output
        })

    return result
