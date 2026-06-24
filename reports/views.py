# reports/views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Q
from team.models import TeamMember
from project.models import Project, Category
from tasks.models import Task
from monitoring.models import UserActivity
from django.http import HttpResponse
from .models import ProjectDocument
from django.http import FileResponse, Http404
import mimetypes

from openpyxl import Workbook


def check_manager_or_tl(user):
    """Check if user is Manager or Team Leader"""
    try:
        team_member = user.team_member
        # Check if Management designation or Team Leader
        if (team_member.department and team_member.department.name == 'Management') or team_member.is_team_leader:
            return True
    except:
        pass
    return False


@login_required
def employee_performance(request, employee_id=None):
    """View individual employee performance - Only for Managers and TLs"""
    
    # Check permissions
    if not check_manager_or_tl(request.user):
        messages.error(request, 'You do not have permission to access this page. Only Managers and Team Leaders can view reports.')
        return redirect('dashboard:index')
    
    # Get all employees for dropdown
    employees = TeamMember.objects.all().order_by('full_name')
    
    employee_data = None
    if employee_id:
        employee = get_object_or_404(TeamMember, id=employee_id)
        
        # Get projects where employee is a team member OR a team leader
        projects = Project.objects.filter(
            Q(team_members=employee) | Q(team_leaders=employee)
        ).distinct()
        
        # Get all Todos assigned to this employee (by name)
        # Note: Todo assignment is by name (char field), so we match by full_name
        from todo.models import Todo
        from datetime import date
        
        assigned_todos = Todo.objects.filter(assignee=employee.full_name)
        
        # Task (Todo) statistics
        total_tasks = assigned_todos.count()
        todo_tasks = assigned_todos.filter(status='todo').count()
        in_progress_tasks = assigned_todos.filter(status='inprogress').count()
        completed_tasks = assigned_todos.filter(status='done').count()
        
        # Calculate completion rate
        completion_rate = (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0
        
        # Project statistics (based on projects list above)
        total_projects = projects.count()
        active_projects = projects.filter(status='In Progress').count()
        completed_projects = projects.filter(status='Completed').count()
        
        # Tasks by project (using Todos)
        tasks_by_project = []
        for project in projects:
            # Get todos for this project assigned to this user
            project_todos = assigned_todos.filter(task__project=project)
            
            # Skip projects with no assigned todos if you only want to show active work
            # But requirement says "Tasks by Project... show that person count"
            
            count_total = project_todos.count()
            if count_total > 0: # Only showing projects where they have work
                tasks_by_project.append({
                    'project': project,
                    'total': count_total,
                    'todo': project_todos.filter(status='todo').count(),
                    'in_progress': project_todos.filter(status='inprogress').count(),
                    'completed': project_todos.filter(status='done').count(),
                })
        
        # Pending Tasks (Todos) for the Table
        pending_todos_qs = assigned_todos.exclude(status='done').order_by('due_date')
        pending_todos_data = []
        today = date.today()
        
        for todo in pending_todos_qs:
            time_left = None
            if todo.due_date:
                delta = (todo.due_date - today).days
                if delta < 0:
                    time_left = f"{abs(delta)} days"
                elif delta == 0:
                    time_left = "Due Today"
                else:
                    time_left = f"{delta} days left"
            else:
                time_left = "No Due Date"

            pending_todos_data.append({
                'obj': todo,
                'project_name': todo.task.project.title,
                'title': todo.title,
                'requested_date': todo.created_at,
                'due_date': todo.due_date,
                'time_left': time_left,
                'is_overdue': (todo.due_date and (todo.due_date < today)),
                'status': todo.get_status_display()
            })

        employee_data = {
            'employee': employee,
            'projects': projects,
            'total_projects': total_projects,
            'active_projects': active_projects,
            'completed_projects': completed_projects,
            'total_tasks': total_tasks,
            'todo_tasks': todo_tasks,
            'in_progress_tasks': in_progress_tasks,
            'completed_tasks': completed_tasks,
            'completion_rate': round(completion_rate, 1),
            'tasks_by_project': tasks_by_project,
            'recent_tasks': pending_todos_data, # Renamed but keeping key for safety, structure changed
        }
    
    context = {
        'employees': employees,
        'employee_data': employee_data,
        'selected_employee_id': int(employee_id) if employee_id else None,
        'designation': request.user.team_member.designation,
    }
    
    return render(request, 'reports/employee_performance.html', context)


@login_required
def reports_dashboard(request):
    """Main reports dashboard with overview statistics - Only for Managers and TLs"""
    
    # Check permissions
    if not check_manager_or_tl(request.user):
        messages.error(request, 'You do not have permission to access this page. Only Managers and Team Leaders can view reports.')
        return redirect('dashboard:index')
    
    # Overall statistics
    total_projects = Project.objects.count()
    total_tasks = Task.objects.count()
    total_employees = TeamMember.objects.count()
    
    # Project status breakdown
    projects_planning = Project.objects.filter(status='Planning').count()
    projects_in_progress = Project.objects.filter(status='In Progress').count()
    projects_review = Project.objects.filter(status='Review').count()
    projects_completed = Project.objects.filter(status='Completed').count()
    
    # Task status breakdown
    tasks_todo = Task.objects.filter(status='Todo').count()
    tasks_in_progress = Task.objects.filter(status='In Progress').count()
    tasks_completed = Task.objects.filter(status='Completed').count()
    
    # Employee workload (top 10 employees with most tasks)
    employee_workload = TeamMember.objects.annotate(
        total_tasks=Count('assigned_tasks'),
        pending_tasks=Count('assigned_tasks', filter=Q(assigned_tasks__status__in=['Todo', 'In Progress'])),
        completed_tasks_count=Count('assigned_tasks', filter=Q(assigned_tasks__status='Completed'))
    ).filter(total_tasks__gt=0).order_by('-total_tasks')[:10]
    
    # Projects by category
    projects_by_category = []
    for category in Category.objects.all():
        count = category.project_set.count()
        if count > 0:
            projects_by_category.append({
                'name': category.name,
                'count': count
            })
    
    # Department statistics
    departments = TeamMember.objects.values('department').annotate(
        count=Count('id')
    ).order_by('-count')
    
    context = {
        'total_projects': total_projects,
        'total_tasks': total_tasks,
        'total_employees': total_employees,
        'projects_planning': projects_planning,
        'projects_in_progress': projects_in_progress,
        'projects_review': projects_review,
        'projects_completed': projects_completed,
        'tasks_todo': tasks_todo,
        'tasks_in_progress': tasks_in_progress,
        'tasks_completed': tasks_completed,
        'employee_workload': employee_workload,
        'projects_by_category': projects_by_category,
        'departments': departments,
    }
    
    return render(request, 'reports/reports_dashboard.html', context)


@login_required
def project_report(request):
    """Detailed project report - Only for Managers and TLs"""
    
    # Check permissions
    if not check_manager_or_tl(request.user):
        messages.error(request, 'You do not have permission to access this page. Only Managers and Team Leaders can view reports.')
        return redirect('dashboard:index')
    
    projects = Project.objects.all().annotate(
        total_tasks=Count('tasks'),
        completed_tasks=Count('tasks', filter=Q(tasks__status='Completed')),
        pending_tasks=Count('tasks', filter=Q(tasks__status__in=['Todo', 'In Progress'])),
        team_size=Count('team_members')
    ).order_by('-created_at')
    
    # Calculate completion percentage for each project
    projects_data = []
    for project in projects:
        completion_percentage = 0
        if project.total_tasks > 0:
            completion_percentage = round((project.completed_tasks / project.total_tasks) * 100, 1)
        
        projects_data.append({
            'project': project,
            'total_tasks': project.total_tasks,
            'completed_tasks': project.completed_tasks,
            'pending_tasks': project.pending_tasks,
            'team_size': project.team_size,
            'completion_percentage': completion_percentage,
        })
    
    context = {
        'projects_data': projects_data,
        'designation': request.user.team_member.designation if hasattr(request.user, 'team_member') and request.user.team_member else 'N/A',
    }
    
    return render(request, 'reports/project_report.html', context)


@login_required
def employee_report(request):
    """Detailed employee report - Only for Managers and TLs"""
    
    # Check permissions
    if not check_manager_or_tl(request.user):
        messages.error(request, 'You do not have permission to access this page. Only Managers and Team Leaders can view reports.')
        return redirect('dashboard:index')
    
    from todo.models import Todo
    
    # Get all employees
    employees = TeamMember.objects.all().order_by('full_name')
    
    # Get subquery stats for Todos grouped by assignee name
    # We use Todo statuses: 'todo', 'inprogress', 'done'
    todo_stats = Todo.objects.values('assignee').annotate(
        total=Count('id'),
        todo=Count('id', filter=Q(status='todo')),
        inprogress=Count('id', filter=Q(status='inprogress')),
        done=Count('id', filter=Q(status='done'))
    )
    
    # Create a lookup dictionary for stats
    stats_dict = {s['assignee']: s for s in todo_stats}
    
    # Calculate completion rate for each employee
    employees_data = []
    for employee in employees:
        stats = stats_dict.get(employee.full_name, {'total': 0, 'todo': 0, 'inprogress': 0, 'done': 0})
        
        total_tasks = stats['total']
        todo_tasks = stats['todo']
        in_progress_tasks = stats['inprogress']
        completed_tasks = stats['done']
        
        # Get project count (this can still be from project_memberships relation)
        total_projects = employee.project_memberships.count()
        
        completion_rate = 0
        if total_tasks > 0:
            completion_rate = round((completed_tasks / total_tasks) * 100, 1)
        
        employees_data.append({
            'employee': employee,
            'total_tasks': total_tasks,
            'todo_tasks': todo_tasks,
            'in_progress_tasks': in_progress_tasks,
            'completed_tasks': completed_tasks,
            'total_projects': total_projects,
            'completion_rate': completion_rate,
        })
    
    context = {
        'employees_data': employees_data,
        'designation': request.user.team_member.designation if hasattr(request.user, 'team_member') and request.user.team_member else 'N/A',
    }
    
    return render(request, 'reports/employee_report.html', context)


def format_seconds(seconds):
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    return f"{hours:02}:{minutes:02}:{secs:02}"


@login_required
def activity_report(request):

    activities = UserActivity.objects.select_related(
        'team_member'
    ).order_by('-date')

    for activity in activities:
        activity.active_time = format_seconds(activity.active_seconds)
        activity.idle_time = format_seconds(activity.idle_seconds)

    context = {
        'activities': activities
    }

    return render(
        request,
        'reports/activity_report.html',
        context
    )


def download_activity_excel(request):

    wb = Workbook()
    ws = wb.active
    ws.title = "Activity Report"

    ws.append([
        "Date",
        "Screen Time",
        "Idle Time",
        "Productive %"
    ])

    activities = UserActivity.objects.filter(
        team_member__full_name="vinish"
    ).order_by('-date')[:7]

    for activity in activities:

        total = activity.active_seconds + activity.idle_seconds

        productive = (
            round((activity.active_seconds / total) * 100)
            if total > 0 else 0
        )

        ws.append([
    str(activity.date),
    format_seconds(activity.active_seconds),
    format_seconds(activity.idle_seconds),
    f"{productive}%"
])

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

    response['Content-Disposition'] = (
        'attachment; filename=activity_report.xlsx'
    )

    wb.save(response)

    return response


@login_required
def documentation(request):

    step = request.session.get('doc_step', 'flow_scope')

    document_names = {
        'flow_scope': 'Flow & Scope Document',
        'proposal': 'Proposal Document',
        'completion': 'Completion Document'
    }

    if request.method == "POST":

        uploaded_file = request.FILES.get("document")
        project_id = request.POST.get("project_id")
        document_type = request.POST.get('document_type')

        if uploaded_file:

            ProjectDocument.objects.create(
                project_id=project_id,
                document_type=document_type,
                file=uploaded_file
            )

            messages.success(
                 request,
                 f"{document_type.replace('_', ' ').title()} uploaded successfully ✅"

)

        return redirect('reports:documentation')

    projects = Project.objects.all()

    context = {
        'designation': request.user.team_member.designation
        if hasattr(request.user, 'team_member')
        else 'N/A',

        'step': step,

        'document_name': document_names.get(
            step,
            'Flow & Scope Document'
        ),

        'projects': projects
    }

    return render(
        request,
        'reports/documentation.html',
        context
    )

   

def view_documents(request, project_id):
    project = get_object_or_404(Project, id=project_id)

    documents = ProjectDocument.objects.filter(
        project=project
    )

    return render(
        request,
        "reports/view_documents.html",
        {
            "project": project,
            "documents": documents
        }
    )


@login_required
def document_file(request, doc_id):
    """Serve a document (preview or download) with permission checks."""
    doc = get_object_or_404(ProjectDocument, id=doc_id)
    project = doc.project

    # Determine team_member for the current user (if linked)
    team_member = getattr(request.user, 'team_member', None)

    allowed = False
    if team_member:
        if project.team_members.filter(id=team_member.id).exists():
            allowed = True
        if project.team_leaders.filter(id=team_member.id).exists():
            allowed = True
        if team_member.department and team_member.department.name == 'Management':
            allowed = True

    if not allowed:
        messages.error(request, "You do not have permission to access this document.")
        raise Http404("Not found")

    # Determine disposition: inline preview or attachment download
    download = request.GET.get('download') in ['1', 'true', 'yes']

    # Try to guess content type
    filename = doc.file.name
    content_type, _ = mimetypes.guess_type(filename)
    if not content_type:
        content_type = 'application/octet-stream'

    try:
        fh = doc.file.open('rb')
        response = FileResponse(fh, content_type=content_type)
        if download:
            response['Content-Disposition'] = f'attachment; filename="{filename.split("/")[-1]}"'
        else:
            # inline preview
            response['Content-Disposition'] = f'inline; filename="{filename.split("/")[-1]}"'
        return response
    except Exception:
        raise Http404("File not available")