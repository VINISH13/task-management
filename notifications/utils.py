from .models import Notification
from django.utils.html import mark_safe
import logging

logger = logging.getLogger(__name__)

def create_notification(recipient, sender, notif_type, project=None, todo=None):
    try:
        messages = {
            'project_added': mark_safe(f'{sender.username} added you to project <strong>{project.title if project else "Unknown Project"}</strong>'),
            'task_created': mark_safe(f'{sender.username} assigned you a new task titled <strong>{todo.title if todo else "Unknown Task"}</strong> in the project <strong>{todo.task.project.title if todo and todo.task and todo.task.project else "Unknown Project"}</strong>'),
            'task_comment': mark_safe(f'{sender.username} commented on task <strong>{todo.title if todo else "Unknown Task"}</strong> in project <strong>{todo.task.project.title if todo and todo.task and todo.task.project else "Unknown Project"}</strong>'),
        }
        Notification.objects.create(
            recipient=recipient,
            sender=sender,
            type=notif_type,
            message=messages[notif_type],
            project=project,
        )
        logger.info(f"Notification created for {recipient.username}, type {notif_type}")
        print(f"DEBUG: Notification created successfully for {recipient.username}")
    except Exception as e:
        logger.error(f"Failed to create notification: {e}")
        print(f"DEBUG: Failed to create notification: {e}")