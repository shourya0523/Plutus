from __future__ import annotations

from plutus.domain.enums import JobStatus
from plutus.domain.ids import new_id
from plutus.domain.persistence import JobRow


class JobQueue:
    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    def enqueue(self, job_type: str, payload: dict) -> str:
        job_id = new_id("job")
        session = self.session_factory()
        try:
            session.add(JobRow(job_id=job_id, job_type=job_type, status=JobStatus.QUEUED.value, payload=payload))
            session.commit()
        finally:
            session.close()
        return job_id

    def run_once(self, handlers: dict) -> int:
        session = self.session_factory()
        n = 0
        try:
            rows = session.query(JobRow).filter(JobRow.status == JobStatus.QUEUED.value).all()
            for row in rows:
                row.status = JobStatus.RUNNING.value
                session.commit()
                try:
                    handlers[row.job_type](row.payload)
                    row.status = JobStatus.COMPLETED.value
                except Exception as exc:  # noqa: BLE001
                    row.status = JobStatus.FAILED.value
                    row.payload = {**row.payload, "error": str(exc)}
                session.commit()
                n += 1
        finally:
            session.close()
        return n
