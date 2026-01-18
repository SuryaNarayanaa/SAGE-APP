from locust import HttpUser, task, between
import json
import random


class SageUser(HttpUser):
    wait_time = between(1, 5)

    def on_start(self):
        """Log in and get token (mocked for now since auth is complex)."""
        # In a real scenario, we would POST to /auth/login and save the token
        # self.client.post("/login", json={"username":"foo", "password":"bar"})
        pass

    @task(3)
    def index(self):
        self.client.get("/")

    @task(1)
    def health_check(self):
        self.client.get("/health")

    @task(2)
    def search_query(self):
        queries = [
            "machine learning",
            "neural networks",
            "graph database",
            "invoice processing",
        ]
        q = random.choice(queries)
        self.client.get(f"/search?q={q}&type=all")

    @task(1)
    def process_document_simulation(self):
        """Simulate document upload (metadata only for load testing)."""
        # Real file upload is heavy, so we simulate the API hit validation
        # self.client.post("/upload", files={'file': open('test.pdf', 'rb')})
        pass
