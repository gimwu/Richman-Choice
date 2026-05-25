from apscheduler.schedulers.background import BackgroundScheduler


def start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler()

    # TODO: add real market ingestion jobs.
    scheduler.add_job(lambda: None, "interval", minutes=30, id="heartbeat_ingestion_placeholder")
    scheduler.start()
    return scheduler
