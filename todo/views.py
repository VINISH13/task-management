from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse
from datetime import datetime
import json
from .models import Todo, Comment
from tasks.models import Task
from team.models import TeamMember
from notifications.utils import create_notification
from notifications.models import Notification
from django.contrib.auth import get_user_model
from django.utils.timesince import timesince

CustomUser = get_user_model()

@login_required
def todo_list(request, task_id):
    task = get_object_or_404(Task, id=task_id)
    project = task.project 
    # Include both team members and team leaders
    team_members = TeamMember.objects.filter(
        Q(id__in=project.team_members.values_list('id', flat=True)) |
        Q(id__in=project.team_leaders.values_list('id', flat=True))
    ).distinct()
    
    if request.method == 'POST':
        title = request.POST.get('taskTitle')
        description = request.POST.get('taskDescription', '')
        assignee = request.POST.get('assignee', '')
        priority = request.POST.get('priority', 'Medium')
        due_date_str = request.POST.get('dueDate')
        attachment = request.FILES.get('attachment')

        if not title:
            messages.error(request, 'Please fill all required fields.')
            return redirect('todo:todo_list', task_id=task.id)

        try:
            due_date = None
            if due_date_str:
                due_date = datetime.strptime(due_date_str, '%Y-%m-%d').date()

            todo = Todo.objects.create(
                task=task,
                title=title,
                description=description,
                assignee=assignee,
                priority=priority,
                due_date=due_date,
                attachment=attachment,
                created_by=request.user
            )

            # Notify only the assignee if specified
            if assignee:
                try:
                    member = TeamMember.objects.get(full_name=assignee)
                    recipient = member.user or member.created_by  
                    print(f"DEBUG: Assignee recipient: {recipient}")
                    if recipient and recipient != request.user:
                        print(f"DEBUG: Creating assignee notification for {recipient.username}")
                        create_notification(
                            recipient=recipient,
                            sender=request.user,
                            notif_type="task_created",
                            todo=todo,
                        )
                except TeamMember.DoesNotExist:
                    print(f"DEBUG: Assignee {assignee} not found")
                    pass 

            recent_notifs = Notification.objects.filter(recipient__isnull=False).order_by('-id')[:5]
            print(f"DEBUG: Recent notifications: {[str(n.message) for n in recent_notifs]}")

            messages.success(request, 'Todo created successfully!')
        except ValueError as e:
            messages.error(request, f'Invalid due date format: {str(e)}')
            print(f"DEBUG: ValueError: {e}")
        except Exception as e:
            messages.error(request, f'Error creating todo: {str(e)}')
            print(f"DEBUG: Exception: {e}")
        return redirect('todo:todo_list', task_id=task.id)

    todos = task.todos.all()
    todo_todos = todos.filter(status='todo')
    inprogress_todos = todos.filter(status='inprogress')
    done_todos = todos.filter(status='done')
    designation = 'N/A'
    if request.user.is_authenticated:

        if hasattr(request.user, 'team_member') and request.user.team_member:
            designation = request.user.team_member.designation
        else:

            try:
                team_member = TeamMember.objects.get(username=request.user.username)
                designation = team_member.designation
            except TeamMember.DoesNotExist:

                try:
                    full_name = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.username
                    team_member = TeamMember.objects.get(Q(full_name__icontains=request.user.username) | Q(full_name__icontains=full_name))
                    designation = team_member.designation
                    team_member.user = request.user
                    team_member.username = request.user.username
                    team_member.save()
                except (TeamMember.DoesNotExist, TeamMember.MultipleObjectsReturned):
                    pass

    notifications = Notification.objects.filter(recipient=request.user, is_read=False).order_by('-created_at')[:10]
    notification_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    
    return render(request, 'todo.html', {
        'task': task,
        'project': project,  
        'team_members': team_members,  
        'todo_todos': todo_todos,
        'inprogress_todos': inprogress_todos,
        'done_todos': done_todos,
        'designation': designation,
        'notifications': notifications,
        'notification_count': notification_count
    })

@login_required
def update_todo_status(request, todo_id):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            new_status = data.get('status')
        except (json.JSONDecodeError, KeyError):
            return JsonResponse({'success': False})
        
        todo = get_object_or_404(Todo, id=todo_id)
        if new_status in ['todo', 'inprogress', 'done']:
            todo.status = new_status
            todo.save()
            return JsonResponse({'success': True})
    return JsonResponse({'success': False})

@login_required
def update_todo(request, todo_id):
    if request.method == 'POST':
        todo = get_object_or_404(Todo, id=todo_id)
        title = request.POST.get('title')
        if not title:
            return JsonResponse({'success': False, 'error': 'Title is required'})
        description = request.POST.get('description', '')
        assignee = request.POST.get('assignee', '')
        priority = request.POST.get('priority', 'Medium')
        due_date_str = request.POST.get('due_date')
        old_assignee = todo.assignee
        try:
            due_date = None
            if due_date_str:
                due_date = datetime.strptime(due_date_str, '%Y-%m-%d').date()
            todo.title = title
            todo.description = description
            todo.assignee = assignee
            todo.priority = priority
            todo.due_date = due_date
            if 'attachment' in request.FILES:
                todo.attachment = request.FILES['attachment']
            todo.save()

            if assignee and assignee != old_assignee:
                try:
                    member = TeamMember.objects.get(full_name=assignee)
                    recipient = member.user or member.created_by 
                    if recipient and recipient != request.user:
                        create_notification(
                            recipient=recipient,
                            sender=request.user,
                            notif_type="task_created", 
                            todo=todo,
                        )
                except TeamMember.DoesNotExist:
                    pass  

            return JsonResponse({'success': True})
        except ValueError:
            return JsonResponse({'success': False, 'error': 'Invalid due date format'})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return JsonResponse({'success': False})

@login_required
def delete_todo(request, todo_id):
    if request.method == 'POST':
        todo = get_object_or_404(Todo, id=todo_id)
        todo.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False})

@login_required
def get_comments(request, todo_id):
    todo = get_object_or_404(Todo, id=todo_id)
    comments = todo.comments.select_related('author').order_by('-created_at')[:10]
    data = []
    for c in comments:
        author_name = c.author.get_full_name() or c.author.username
        initials = author_name[:2].upper()
        data.append({
            'author': c.author.username,
            'initials': initials,
            'text': c.text,
            'time': timesince(c.created_at),
        })
    return JsonResponse({'comments': data})

@login_required
def add_comment(request, todo_id):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            text = data.get('text')
        except (json.JSONDecodeError, KeyError):
            return JsonResponse({'success': False})
        
        if not text:
            return JsonResponse({'success': False})
        
        todo = get_object_or_404(Todo, id=todo_id)
        comment = Comment.objects.create(todo=todo, author=request.user, text=text)
        
        # Notify assignee if different from commenter
        if todo.assignee:
            try:
                assignee_member = TeamMember.objects.get(full_name=todo.assignee)
                assignee_user = assignee_member.user
                if assignee_user and assignee_user != request.user:
                    create_notification(
                        recipient=assignee_user,
                        sender=request.user,
                        notif_type='task_comment',
                        todo=todo
                    )
            except TeamMember.DoesNotExist:
                pass
        
        # Notify project manager if different from commenter
        project = todo.task.project
        if project.manager_name:
            try:
                manager_member = TeamMember.objects.get(full_name=project.manager_name)
                manager_user = manager_member.user
                if manager_user and manager_user != request.user:
                    create_notification(
                        recipient=manager_user,
                        sender=request.user,
                        notif_type='task_comment',
                        todo=todo
                    )
            except TeamMember.DoesNotExist:
                pass
        
        author_name = request.user.get_full_name() or request.user.username
        initials = author_name[:2].upper()
        return JsonResponse({
            'success': True,
            'comment': {
                'author': request.user.username,
                'initials': initials,
                'text': text,
                'time': 'Just now'
            }
        })
    return JsonResponse({'success': False})