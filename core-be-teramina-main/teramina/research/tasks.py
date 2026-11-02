from celery import shared_task

from .services import execute_run


@shared_task(name="research.execute", acks_late=True, reject_on_worker_lost=True,
             soft_time_limit=320, time_limit=340)
def execute_experiment(run_id):
    execute_run(run_id)
