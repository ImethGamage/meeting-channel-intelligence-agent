import logging
from datetime import datetime, UTC
from apscheduler.schedulers.background import BackgroundScheduler
from backend.app.services.digest_service import DigestService
from backend.app.database import get_db_connection

logger = logging.getLogger(__name__)

def run_scheduled_digest():
    """
    Scheduled job callback to trigger the daily digest generation.
    """
    logger.info("Executing scheduled daily digest job...")
    conn = get_db_connection()
    try:
        service = DigestService()
        target_date = datetime.now(UTC).date().isoformat()
        digest = service.generate_daily_digest(conn, target_date)
        logger.info(f"Scheduled digest created successfully for date {target_date} with ID {digest['id']}")
    except Exception as e:
        logger.error(f"Failed executing scheduled digest: {str(e)}")
    finally:
        conn.close()

# Initialize background scheduler
scheduler = BackgroundScheduler()

def start_scheduler():
    """
    Starts the APScheduler background worker and registers daily job.
    """
    # Daily at 18:00 local time
    scheduler.add_job(run_scheduled_digest, 'cron', hour=18, minute=0, id='daily_digest_job')
    scheduler.start()
    logger.info("Background scheduler initialized and started.")

def stop_scheduler():
    """
    Stops the background scheduler worker.
    """
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Background scheduler shut down successfully.")
