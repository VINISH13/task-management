from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from .models import Project, Category
from team.models import TeamMember
from notifications.utils import create_notification
from notifications.models import Notification
from django.contrib.auth import get_user_model
from reports.models import ProjectDocument

CustomUser = get_user_model()


def _get_user_permissions(request):
    """
    Central helper to determine:
        team_member, is_management, is_team_leader, designation
    Used in all views to avoid code duplication.
    """
    team_member = None
    is_management = False
    is_team_leader = False
    designation = 'N/A'

    if request.user.is_authenticated:
        # 1. Direct OneToOne link
        if hasattr(request.user, 'team_member') and request.user.team_member:
            team_member = request.user.team_member
            designation = team_member.designation
            is_management = team_member.department and team_member.department.name == "Management"
            is_team_leader = team_member.is_team_leader

        else:
            # 2. Exact username match
            try:
                team_member = TeamMember.objects.get(username=request.user.username)
                designation = team_member.designation
                is_management = team_member.department and team_member.department.name == "Management"
                is_team_leader = team_member.is_team_leader
            except TeamMember.DoesNotExist:
                # 3. Fuzzy full-name match
                try:
                    full_name = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.username
                    team_member = TeamMember.objects.get(
                        Q(full_name__icontains=request.user.username) |
                        Q(full_name__icontains=full_name)
                    )
                    designation = team_member.designation
                    is_management = team_member.department and team_member.department.name == "Management"
                    is_team_leader = team_member.is_team_leader

                    # Auto-link for future logins
                    team_member.user = request.user
                    team_member.username = request.user.username
                    team_member.save()
                except (TeamMember.DoesNotExist, TeamMember.MultipleObjectsReturned):
                    pass
    return team_member, is_management, is_team_leader, designation


@login_required
def project_list(request):
    team_member, is_management, is_team_leader, designation = _get_user_permissions(request)
    can_manage_projects = is_management or is_team_leader

    # Filter projects by role
    if is_management:
        projects = Project.objects.all()
    elif is_team_leader:
        # TLs see projects they lead OR are members of
        projects = Project.objects.filter(
            Q(team_members__username=request.user.username) |
            Q(team_leaders__username=request.user.username)
        ).distinct()
    else:
        # Regular members see only projects they are members of
        projects = Project.objects.filter(team_members__username=request.user.username).distinct()

    # Dropdown data
    managers = TeamMember.objects.filter(department__name="Management")
    employees = TeamMember.objects.exclude(department__name="Management")
    team_leaders = TeamMember.objects.filter(is_team_leader=True)
    categories = Category.objects.all()

    # Notifications
    notifications = Notification.objects.filter(
        recipient=request.user, is_read=False
    ).order_by('-created_at')[:10]
    notification_count = Notification.objects.filter(
        recipient=request.user, is_read=False
    ).count()

    return render(
        request,
        "project.html",
        {
            "projects": projects,
            "managers": managers,
            "employees": employees,
            "team_leaders": team_leaders,
            "categories": categories,
            "designation": designation,
            "notifications": notifications,
            "notification_count": notification_count,
            "is_management": is_management,          # kept for legacy
            "can_manage_projects": can_manage_projects,  # NEW: used in template
            "documents": ProjectDocument.objects.all().order_by('-uploaded_at'),
        },
    )


@login_required
def create_category(request):
    team_member, is_management, is_team_leader, designation = _get_user_permissions(request)
    can_manage_projects = is_management or is_team_leader

    if not can_manage_projects:
        messages.error(request, "You do not have permission to create categories.")
        return redirect("project:project_list")

    if request.method == "POST":
        name = request.POST.get("categoryName")

        if name:
            try:
                Category.objects.create(name=name)
                messages.success(request, "Category created successfully!")
            except Exception as e:
                messages.error(request, f"Error creating category: {str(e)}")
        else:
            messages.error(request, "Please enter a category name.")

        return redirect("project:project_list")

    return redirect("project:project_list")  # Form is in project.html


@login_required
def create_project(request):
    team_member, is_management, is_team_leader, designation = _get_user_permissions(request)
    can_manage_projects = is_management or is_team_leader

    if not can_manage_projects:
        messages.error(request, "You do not have permission to create projects.")
        return redirect("project:project_list")

    team_leaders = TeamMember.objects.filter(is_team_leader=True)
    categories = Category.objects.all()
    managers = TeamMember.objects.filter(department__name="Management")
    employees = TeamMember.objects.exclude(department__name="Management")

    if request.method == "POST":
        title = request.POST.get("projectTitle", "").strip()
        description = request.POST.get("projectDescription", "")
        categories_input = request.POST.getlist("categories")
        status = request.POST.get("status")
        manager_name = request.POST.get("projectManager", "").strip()
        team_members_input = request.POST.getlist("teamMembers")
        team_leader_input = request.POST.getlist("teamLeader")
        attachment = request.FILES.get("attachment")

        if not title or not status:
            messages.error(request, "Please fill all required fields.")
            return redirect("project:project_list")

        # Exact Duplicate Check Only
        if Project.objects.filter(title__iexact=title).exists():
            messages.error(
                request,
                f'Project "{title}" already exists. Please use a different project name.'
            )
            return redirect("project:project_list")

        try:
            project = Project.objects.create(
                title=title,
                description=description,
                status=status,
                manager_name=manager_name,
                attachment=attachment,
            )

            # Categories
            if categories_input:
                cats = Category.objects.filter(
                    id__in=[int(i) for i in categories_input]
                )
                project.categories.add(*cats)

            # Team Members + Notifications
            if team_members_input:
                members = TeamMember.objects.filter(
                    id__in=[int(i) for i in team_members_input]
                )
                project.team_members.add(*members)

                for member in members:
                    user = member.user or member.created_by
                    if user and user != request.user:
                        create_notification(
                            recipient=user,
                            sender=request.user,
                            notif_type="project_added",
                            project=project,
                        )

            # Team Leaders
            if team_leader_input:
                leaders = TeamMember.objects.filter(
                    id__in=[int(i) for i in team_leader_input]
                )
                project.team_leaders.add(*leaders)

            messages.success(request, "Project created successfully!")
            return redirect("project:project_list")

        except Exception as e:
            messages.error(request, f"Error creating project: {str(e)}")
            return redirect("project:project_list")

    return redirect("project:project_list")

@login_required
def update_project(request, pk):
    team_member, is_management, is_team_leader, designation = _get_user_permissions(request)
    can_manage_projects = is_management or is_team_leader

    if not can_manage_projects:
        messages.error(request, "You do not have permission to update projects.")
        return redirect("project:project_list")

    project = get_object_or_404(Project, pk=pk)
    team_leaders = TeamMember.objects.filter(is_team_leader=True)
    categories = Category.objects.all()
    managers = TeamMember.objects.filter(department__name="Management")
    employees = TeamMember.objects.exclude(department__name="Management")

    if request.method == "POST":
        title = request.POST.get("projectTitle")
        description = request.POST.get("projectDescription", "")
        categories_input = request.POST.getlist("categories")
        status = request.POST.get("status")
        manager_name = request.POST.get("projectManager", "").strip()
        team_members_input = request.POST.getlist("teamMembers")
        team_leader_input = request.POST.getlist("teamLeader")
        attachment = request.FILES.get("attachment")

        if not all([title, status]):
            messages.error(request, "Please fill all required fields.")
            return redirect("project:project_list")

        try:
            project.title = title
            project.description = description
            project.status = status
            project.manager_name = manager_name
            if attachment:
                project.attachment = attachment
            project.save()

            # Update categories
            project.categories.clear()
            if categories_input:
                cats = Category.objects.filter(id__in=[int(i) for i in categories_input])
                project.categories.add(*cats)

            # Update team members + notify new ones
            existing = set(project.team_members.all())
            new_ids = [int(i) for i in team_members_input] if team_members_input else []
            new_members = set(TeamMember.objects.filter(id__in=new_ids))

            for member in new_members - existing:
                user = member.user or member.created_by
                if user and user != request.user:
                    create_notification(
                        recipient=user,
                        sender=request.user,
                        notif_type="project_added",
                        project=project,
                    )

            project.team_members.clear()
            project.team_members.add(*new_members)

            # Update team leaders
            project.team_leaders.clear()
            if team_leader_input:
                leaders = TeamMember.objects.filter(id__in=[int(i) for i in team_leader_input])
                project.team_leaders.add(*leaders)

            messages.success(request, "Project updated successfully!")
            return redirect("project:project_list")
        except Exception as e:
            messages.error(request, f"Error updating project: {str(e)}")
            return redirect("project:project_list")

    return redirect("project:project_list")  # Edit form filled via JS


@login_required
def delete_project(request, pk):
    team_member, is_management, is_team_leader, designation = _get_user_permissions(request)
    can_manage_projects = is_management or is_team_leader

    if not can_manage_projects:
        messages.error(request, "You do not have permission to delete projects.")
        return redirect("project:project_list")

    project = get_object_or_404(Project, pk=pk)
    project.delete()
    messages.success(request, "Project deleted successfully!")
    return redirect("project:project_list")