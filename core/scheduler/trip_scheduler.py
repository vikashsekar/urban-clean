import time
from core.collection.collection_manager import run_collection_cycle
from core.segregation.segregation_flow import process_segregation_cycle

def start_scheduler_loop(graph, interval_seconds=10):
    """
    Simulates a time-based scheduler that triggers collection and processing cycles.
    In a real system, this could be a cron job or a Celery beat task.
    """
    print(f"Starting trip scheduler with interval {interval_seconds}s...")
    try:
        while True:
            # 1. Trigger Collection assignment
            run_collection_cycle(graph)
            
            # 2. Trigger Segregation flow for dumped waste
            process_segregation_cycle()
            
            # Sleep until next cycle
            time.sleep(interval_seconds)
    except KeyboardInterrupt:
        print("Scheduler stopped.")
