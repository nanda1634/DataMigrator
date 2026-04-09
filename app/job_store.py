import json
import os
import threading
import logging
from typing import List
from app.schemas import MigrationJob

logger = logging.getLogger(__name__)

job_status = {}

def create_job(job: MigrationJob):
    # Informatica-style ID generation
    new_id = max(job_status.keys(), default=0) + 1
    job.job_id = new_id
    job.status = "created"
    
    if not job.description:
        job.description = f"Tables: {', '.join(job.table_names)}"
    
    job_status[new_id] = job
    return job

def update_job(job_id: int, status: str, result: str = None):
    job = job_status.get(job_id)
    if job:
        job.status = status
        if result:
            job.result = result
        logger.info(f"Job {job_id} updated to {status}")
    return job

def get_jobs() -> List[MigrationJob]:
    # Return sorted by ID descending (newest first)
    return sorted(job_status.values(), key=lambda x: x.job_id, reverse=True)