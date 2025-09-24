import schedule
import time
import threading
from datetime import datetime, timedelta
from typing import List, Callable, Optional,Any
import logging

from core.organizer import FileOrganizer

class TaskScheduler:
    """Handles scheduled file organization tasks"""
    
    def __init__(self, config, database, organizer: FileOrganizer):
        self.config = config
        self.db = database
        self.organizer = organizer
        self.logger = logging.getLogger(__name__)
        self._scheduler_thread: Optional[threading.Thread] = None
        self._running = False
        self._status_callback: Optional[Callable[[str], None]] = None
    
    def set_status_callback(self, callback: Callable[[str], None]):
        """Set callback for status updates"""
        self._status_callback = callback
    
    def start_scheduler(self):
        if self._running:
            return
        
        self._running = True
        self._setup_scheduled_tasks()
        self._scheduler_thread = threading.Thread(
            target=self._run_scheduler, daemon=True
        )
        self._scheduler_thread.start()
        self._update_status("Scheduler started")
        self.logger.info("Task scheduler started")
    
    def stop_scheduler(self):
        if not self._running:
            return
        
        self._running = False
        schedule.clear()
        if self._scheduler_thread and self._scheduler_thread.is_alive():
            self._scheduler_thread.join(timeout=5.0)
        self._update_status("Scheduler stopped")
        self.logger.info("Task scheduler stopped")
    
    def _setup_scheduled_tasks(self):
        schedule.clear()
        if not self.config.get('auto_organize', False):
            return
        
        frequency = self.config.get('schedule_frequency', 'daily')
        schedule_time = self.config.get('schedule_time', '09:00')
        
        try:
            if frequency == 'daily':
                schedule.every().day.at(schedule_time).do(self._run_scheduled_organization)
            elif frequency == 'weekly':
                schedule.every().monday.at(schedule_time).do(self._run_scheduled_organization)
            elif frequency == 'hourly':
                schedule.every().hour.do(self._run_scheduled_organization)
            
            self._update_status(f"Scheduled organization: {frequency} at {schedule_time}")
        except Exception as e:
            self.logger.error(f"Error setting up scheduled tasks: {e}")
    
    def _run_scheduler(self):
        while self._running:
            try:
                schedule.run_pending()
                time.sleep(60)
            except Exception as e:
                self.logger.error(f"Scheduler error: {e}")
                time.sleep(60)
    
    def _run_scheduled_organization(self):
        try:
            folders: List[str] = self.config.get('selected_folders', [])
            if not folders:
                self.logger.warning("No folders selected for scheduled organization")
                return
            
            self._update_status("Running scheduled organization...")
            self.logger.info("Starting scheduled file organization")
            
            org_thread = threading.Thread(
                target=self._execute_organization,
                args=(folders,),
                daemon=True
            )
            org_thread.start()
        except Exception as e:
            self.logger.error(f"Error in scheduled organization: {e}")
            self._update_status(f"Scheduled organization failed: {e}")
    
    def _execute_organization(self, folders: List[str]):
        try:
            stats = self.organizer.organize_folders(folders)
            message = (f"Scheduled organization complete: "
                       f"{stats.get('organized_files', 0)} files organized, "
                       f"{stats.get('skipped_files', 0)} skipped, "
                       f"{stats.get('errors', 0)} errors")
            self._update_status(message)
            self.logger.info(message)
        except Exception as e:
            error_msg = f"Scheduled organization failed: {e}"
            self._update_status(error_msg)
            self.logger.error(error_msg)
    
    def update_schedule(self):
        if self._running:
            self._setup_scheduled_tasks()
            self._update_status("Schedule updated")
    
    def get_next_run_time(self) -> Optional[datetime]:
        """Get the next scheduled run time safely, ignoring None"""
        next_runs = [job.next_run for job in schedule.jobs if job.next_run is not None]
        if not next_runs:
            return None
        return min(next_runs)
    
    def get_schedule_info(self) -> dict:
        info = {
            'running': self._running,
            'job_count': len(schedule.jobs),
            'next_run': None,
            'frequency': self.config.get('schedule_frequency', 'daily'),
            'time': self.config.get('schedule_time', '09:00')
        }
        
        next_run = self.get_next_run_time()
        if next_run:
            info['next_run'] = next_run.isoformat()
        
        return info
    
    def add_custom_task(self, name: str, task_func: Callable[[], None], 
                        frequency: str, time_spec: Optional[str] = None):
        try:
            if frequency == 'daily' and time_spec:
                schedule.every().day.at(time_spec).do(task_func).tag(name)
            elif frequency == 'hourly':
                schedule.every().hour.do(task_func).tag(name)
            elif frequency == 'weekly' and time_spec:
                schedule.every().week.do(task_func).tag(name)
            self.logger.info(f"Added custom task: {name}")
        except Exception as e:
            self.logger.error(f"Error adding custom task {name}: {e}")
    
    def remove_custom_task(self, name: str):
        try:
            schedule.clear(name)
            self.logger.info(f"Removed custom task: {name}")
        except Exception as e:
            self.logger.error(f"Error removing custom task {name}: {e}")
    
    def _update_status(self, message: str):
        if self._status_callback:
            self._status_callback(f"[Scheduler] {message}")


class BackgroundTaskManager:
    """Manages background tasks and long-running operations"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self._tasks = {}
        self._task_counter = 0
    
    def run_task(self, task_func: Callable[[], Any], task_name: Optional[str] = None,
                 callback: Optional[Callable[[bool, Any], None]] = None) -> str:
        self._task_counter += 1
        task_id = task_name or f"task_{self._task_counter}"
        
        def wrapper():
            try:
                result = task_func()
                if callback:
                    callback(True, result)
            except Exception as e:
                self.logger.error(f"Background task {task_id} failed: {e}")
                if callback:
                    callback(False, str(e))
            finally:
                self._tasks.pop(task_id, None)
        
        thread = threading.Thread(target=wrapper, daemon=True, name=task_id)
        self._tasks[task_id] = {
            'thread': thread,
            'started': datetime.now(),
            'name': task_name or task_id
        }
        thread.start()
        return task_id
    
    def get_running_tasks(self) -> dict:
        running_tasks = {}
        for task_id, task_info in self._tasks.items():
            if task_info['thread'].is_alive():
                running_tasks[task_id] = {
                    'name': task_info['name'],
                    'started': task_info['started'].isoformat(),
                    'running_time': (datetime.now() - task_info['started']).total_seconds()
                }
        return running_tasks
    
    def stop_all_tasks(self):
        for task_id, task_info in self._tasks.items():
            if task_info['thread'].is_alive():
                self.logger.info(f"Stopping task: {task_id}")
                # Python threads can't be forcefully stopped; tasks must handle stopping internally
        self._tasks.clear()
