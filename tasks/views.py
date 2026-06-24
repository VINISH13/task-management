# tasks/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Count
from .models import Task
from project.models import Project, Category
from todo.models import Todo
from team.models import TeamMember
from notifications.utils import create_notification
from notifications.models import Notification
from django.contrib.auth import get_user_model
from django.db.models import Max, OuterRef, Subquery, Value
from django.db.models.functions import Coalesce
CustomUser = get_user_model()

def _get_user_permissions(request):
    team_member = None
    is_management = False
    is_team_leader = False
    designation = 'N/A'
    if request.user.is_authenticated:
        if hasattr(request.user, 'team_member') and request.user.team_member:
            team_member = request.user.team_member
            designation = team_member.designation
            is_management = team_member.department and team_member.department.name == "Management"
            is_team_leader = team_member.is_team_leader
        else:
            try:
                team_member = TeamMember.objects.get(username=request.user.username)
                designation = team_member.designation
                is_management = team_member.department and team_member.department.name == "Management"
                is_team_leader = team_member.is_team_leader
            except TeamMember.DoesNotExist:
                try:
                    full_name = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.username
                    team_member = TeamMember.objects.get(
                        Q(full_name__icontains=request.user.username) |
                        Q(full_name__icontains=full_name)
                    )
                    designation = team_member.designation
                    is_management = team_member.department and team_member.department.name == "Management"
                    is_team_leader = team_member.is_team_leader
                    team_member.user = request.user
                    team_member.username = request.user.username
                    team_member.save()
                except (TeamMember.DoesNotExist, TeamMember.MultipleObjectsReturned):
                    pass
    return team_member, is_management, is_team_leader, designation

@login_required
def task_list(request):
    team_member, is_management, is_team_leader, designation = _get_user_permissions(request)
    can_manage_tasks = is_management or is_team_leader
    if request.method == "POST":
        if not can_manage_tasks:
            messages.error(request, "You do not have permission to create tasks.")
            return redirect("tasks:task_list")
        project_id = request.POST.get("Project")
        categories_input = request.POST.getlist("categories")
        if not project_id:
            messages.error(request, "Please select a project.")
            return redirect("tasks:task_list")
        try:
            project = Project.objects.get(id=project_id)
            task = Task.objects.create(project=project, created_by=request.user) # SET CREATED_BY
            if categories_input:
                cats = Category.objects.filter(id__in=[int(i) for i in categories_input])
                task.categories.add(*cats)
            notified = set()
            for member in project.team_members.all():
                user = member.user or member.created_by
                if user and user != request.user and user not in notified:
                    create_notification(
                        recipient=user,
                        sender=request.user,
                        notif_type="task_created",
                        project=project,
                    )
                    notified.add(user)
            messages.success(request, "Task created successfully!")
        except Project.DoesNotExist:
            messages.error(request, "Invalid project selected.")
        except Exception as e:
            messages.error(request, f"Error creating task: {str(e)}")
        return redirect("tasks:task_list")
    if is_management:
        visible_projects = Project.objects.all()
    elif is_team_leader:
        visible_projects = Project.objects.filter(
            Q(team_members__username=request.user.username) |
            Q(team_leaders__username=request.user.username)
        ).distinct()
    else:
        visible_projects = Project.objects.filter(team_members__username=request.user.username).distinct()
    projects = visible_projects
    tasks = Task.objects.filter(project__in=visible_projects).select_related("project").annotate(
        todo_count=Count('todos', filter=Q(todos__status='todo')),
        inprogress_count=Count('todos', filter=Q(todos__status='inprogress')),
        done_count=Count('todos', filter=Q(todos__status='done')),
    )
    if is_management:
        total_tasks = Todo.objects.filter(status="todo").count()
        in_progress_count = Todo.objects.filter(status="inprogress").count()
        completed_count = Todo.objects.filter(status="done").count()
    else:
        total_tasks = Todo.objects.filter(task__project__in=visible_projects, status="todo").count()
        in_progress_count = Todo.objects.filter(task__project__in=visible_projects, status="inprogress").count()
        completed_count = Todo.objects.filter(task__project__in=visible_projects, status="done").count()
    categories = Category.objects.all()
    notifications = Notification.objects.filter(recipient=request.user, is_read=False).order_by('-created_at')[:10]
    notification_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    return render(
        request,
        "tasks.html",
        {
            "projects": projects,
            "tasks": tasks,
            "total_tasks": total_tasks,
            "in_progress_count": in_progress_count,
            "completed_count": completed_count,
            "notifications": notifications,
            "notification_count": notification_count,
            "designation": designation,
            "is_management": is_management,
            "can_manage_tasks": can_manage_tasks,
            "categories": categories,
        },
    )

@login_required
def update_task(request, pk):
    team_member, is_management, is_team_leader, designation = _get_user_permissions(request)
    can_manage_tasks = is_management or is_team_leader
    if not can_manage_tasks:
        messages.error(request, "You do not have permission to update tasks.")
        return redirect("tasks:task_list")
    task = get_object_or_404(Task, pk=pk)
    if request.method == "POST":
        project_id = request.POST.get("Project")
        categories_input = request.POST.getlist("categories")
        if not project_id:
            messages.error(request, "Please select a project.")
            return redirect("tasks:task_list")
        try:
            project = Project.objects.get(id=project_id)
            task.project = project
            task.categories.clear()
            if categories_input:
                cats = Category.objects.filter(id__in=[int(i) for i in categories_input])
                task.categories.add(*cats)
            task.save()
            messages.success(request, "Task updated successfully!")
        except Project.DoesNotExist:
            messages.error(request, "Invalid project selected.")
        except Exception as e:
            messages.error(request, f"Error updating task: {str(e)}")
        return redirect("tasks:task_list")
    return redirect("tasks:task_list")

@login_required
def delete_task(request, pk):
    team_member, is_management, is_team_leader, designation = _get_user_permissions(request)
    can_manage_tasks = is_management or is_team_leader
    if not can_manage_tasks:
        messages.error(request, "You do not have permission to delete tasks.")
        return redirect("tasks:task_list")
    task = get_object_or_404(Task, pk=pk)
    task.delete()
    messages.success(request, "Task deleted successfully!")
    return redirect("tasks:task_list")

# NEW VIEW: DETAILED VIEW
@login_required
def detailed_view(request):
    team_member, is_management, is_team_leader, designation = _get_user_permissions(request)
    if not is_management:
        messages.error(request, "Only Management can access the Detailed View.")
        return redirect('tasks:task_list')

    from_date = request.GET.get('from_date')
    end_date   = request.GET.get('end_date')

    if from_date and end_date:
        # Date range mode: filter + order by todo creation
        try:
            todos = Todo.objects.filter(
                created_at__date__gte=from_date,
                created_at__date__lte=end_date
            ).select_related('task__project', 'created_by', 'created_by__team_member')\
             .prefetch_related('task__categories')\
             .order_by('-created_at')
        except ValueError:
            messages.error(request, "Invalid date format. Use YYYY-MM-DD.")
            todos = Todo.objects.none()
    else:
        # Default mode: last 10 most recent todos
        todos = Todo.objects.select_related('task__project', 'created_by', 'created_by__team_member')\
            .prefetch_related('task__categories')\
            .order_by('-created_at')[:10]

    context = {
        'todos': todos,
        'from_date': from_date,
        'end_date': end_date,
        'is_management': is_management,
    }
    return render(request, 'detailed_view.html', context)