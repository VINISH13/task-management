# dashboard/views.py
from django.shortcuts import render
from django.utils import timezone
from django.db.models import Q, Count
from project.models import Project
from tasks.models import Task
from todo.models import Todo
from team.models import TeamMember
from monitoring.models import UserActivity
from notifications.models import Notification


def _get_user_role(request):
    """
    Returns: (is_management, is_tl, team_member, user_projects)
    """
    if not request.user.is_authenticated:
        return False, False, None, Project.objects.none()
    tm = None
    # 1. Direct OneToOne
    if hasattr(request.user, 'team_member') and request.user.team_member:
        tm = request.user.team_member
    else:
        # 2. Match by username
        try:
            tm = TeamMember.objects.get(username=request.user.username)
        except TeamMember.DoesNotExist:
            # 3. Fuzzy full name match
            try:
                full = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.username
                tm = TeamMember.objects.get(
                    Q(full_name__icontains=request.user.username) |
                    Q(full_name__icontains=full)
                )
                tm.user = request.user
                tm.username = request.user.username
                tm.save()
            except (TeamMember.DoesNotExist, TeamMember.MultipleObjectsReturned):
                pass
    if not tm:
        return False, False, None, Project.objects.none()
    is_mgmt = tm.department and tm.department.name == "Management"
    is_tl = tm.is_team_leader
    # Get all user projects
    if is_mgmt:
        user_projects = Project.objects.all()
    else:
        q = Q(team_members=tm)
        if is_tl:
            q |= Q(team_leaders=tm)
        user_projects = Project.objects.filter(q).distinct()
    return is_mgmt, is_tl, tm, user_projects


def index(request):
    now = timezone.now()
    is_mgmt, is_tl, tm, user_projects = _get_user_role(request)
    # GLOBAL COUNTERS FOR NON-MGMT (scoped to user_projects)
    if not is_mgmt and tm:
        total_projects = user_projects.count()
        active_projects = user_projects.exclude(status='Completed').count()
        completed_projects = user_projects.filter(status='Completed').count()
        # Unique non-mgmt team members + leaders across user_projects (include self initially for count adjustment)
        project_members = TeamMember.objects.none()
        for p in user_projects:
            project_members |= p.team_members.all()
            project_members |= p.team_leaders.all()
        non_mgmt_project_members = project_members.exclude(department__name='Management').distinct()
        # Exclude self for count
        team_members_count = non_mgmt_project_members.exclude(id=tm.id).count()
        # Tasks - adjust to match initial requirement: total = pending = todo + inprogress
        if is_tl:
            project_pending_todos = Todo.objects.filter(task__project__in=user_projects, status__in=['todo', 'inprogress'])
            total_tasks = project_pending_todos.count()
            pending_tasks = total_tasks
            completed_tasks = Todo.objects.filter(task__project__in=user_projects, status='done').count()
        else:
            # Employee: only assigned to them
            user_pending_todos = Todo.objects.filter(assignee=tm.full_name, status__in=['todo', 'inprogress'])
            total_tasks = user_pending_todos.count()
            pending_tasks = total_tasks
            completed_tasks = Todo.objects.filter(assignee=tm.full_name, status='done').count()
    elif not is_mgmt:
        # User is not management but has no TeamMember - set defaults
        total_projects = 0
        active_projects = 0
        completed_projects = 0
        team_members_count = 0
        total_tasks = 0
        pending_tasks = 0
        completed_tasks = 0
        non_mgmt_project_members = TeamMember.objects.none()
    else:
        # Management: global
        total_projects = Project.objects.count()
        active_projects = Project.objects.exclude(status='Completed').count()
        completed_projects = Project.objects.filter(status='Completed').count()
        team_members_count = TeamMember.objects.exclude(department__name='Management').count()
        global_pending_todos = Todo.objects.filter(status__in=['todo', 'inprogress'])
        total_tasks = global_pending_todos.count()
        pending_tasks = total_tasks
        completed_tasks = Todo.objects.filter(status='done').count()
    # 1. RECENT TASKS (non-mgmt only: assigned to user, todo/inprogress, in user_projects)
    recent_tasks = Todo.objects.none()
    if not is_mgmt and tm:
        recent_tasks = (
            Todo.objects
            .filter(assignee=tm.full_name, status__in=['todo', 'inprogress'], task__project__in=user_projects)
            .select_related('task', 'task__project')
            .order_by('-created_at')[:6]
        )
    # 2. IDLE – NO PROJECT (Management only)
    members_no_project = TeamMember.objects.none()
    if is_mgmt:
        members_no_project = (
            TeamMember.objects
            .annotate(num_mem=Count('project_memberships'), num_led=Count('led_projects'))
            .filter(num_mem=0, num_led=0)
            .exclude(department__name='Management')
            .order_by('full_name')
        )
    # 3. IDLE – NO TASK (scoped)
    members_no_task = TeamMember.objects.none()
    non_mgmt_members = TeamMember.objects.exclude(department__name='Management')
    if is_mgmt:
        # Global: non-mgmt with projects but no assigned pending todos across all projects
        has_project_members = (
            non_mgmt_members
            .annotate(num_mem=Count('project_memberships'), num_led=Count('led_projects'))
            .filter(Q(num_mem__gt=0) | Q(num_led__gt=0))
        )
        pending_assignees = Todo.objects.filter(status__in=['todo', 'inprogress']).values_list('assignee', flat=True).distinct()
        members_no_task = has_project_members.exclude(full_name__in=pending_assignees).order_by('full_name')
    elif tm:
        # Scoped: non-mgmt project members/leaders (exclude self) with no pending todos in user_projects
        non_mgmt_project_members_excl_self = non_mgmt_project_members.exclude(id=tm.id).distinct()
        pending_assignees = (
            Todo.objects
            .filter(status__in=['todo', 'inprogress'], task__project__in=user_projects)
            .values_list('assignee', flat=True)
            .distinct()
        )
        members_no_task = (
            non_mgmt_project_members_excl_self
            .exclude(full_name__in=pending_assignees)
            .order_by('full_name')
        )
    # 4. TEAM MEMBERS (scoped)
    all_team_members = TeamMember.objects.none()
    if is_mgmt:
        all_team_members = non_mgmt_members.order_by('full_name')
    elif tm:
        # Project team: non-mgmt members/leaders, exclude self
        all_team_members = (
            non_mgmt_project_members
            .exclude(department__name='Management')
            .exclude(id=tm.id)
            .distinct()
            .order_by('full_name')
        )
    # MISC
    designation = tm.designation if tm else 'N/A'
    notifications = Notification.objects.filter(
        recipient=request.user, is_read=False
    ).order_by('-created_at')[:10]
    notification_count = notifications.count()

    # Screen Time & Idle Time
    screen_time = "00:00:00"
    idle_time = "00:00:00"

    active = 0
    idle = 0

    if tm:
        activity = UserActivity.objects.filter(
            team_member=tm,
            date=timezone.now().date()
        ).first()

        if activity:
            active = activity.active_seconds
            idle = activity.idle_seconds

            screen_time = f"{active // 3600:02}:{(active % 3600) // 60:02}:{active % 60:02}"
            idle_time = f"{idle // 3600:02}:{(idle % 3600) // 60:02}:{idle % 60:02}"

    context = {
        'current_time': now.strftime('%I:%M %p IST, %B %d, %Y'),
        'screen_time': screen_time,
        'idle_time': idle_time,
        'active_seconds': active,
        'idle_seconds': idle,
        'total_projects': total_projects,
        'active_projects': active_projects,
        'completed_projects': completed_projects,
        'team_members': team_members_count,
        'total_tasks': total_tasks,
        'pending_tasks': pending_tasks,
        'completed_tasks': completed_tasks,
        'recent_tasks': recent_tasks,
        'members_no_project': members_no_project,
        'members_no_task': members_no_task,
        'all_team_members': all_team_members,
        'designation': designation,
        'notifications': notifications,
        'notification_count': notification_count,
        'is_management': is_mgmt,
        'is_tl': is_tl,
    }

    return render(request, 'dashboard.html', context)