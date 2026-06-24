# team/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
import json
from .models import TeamMember, Department
from django.contrib.auth import get_user_model
from project.models import Project
from todo.models import Todo
from notifications.models import Notification
from django.utils import timezone
from datetime import timedelta

CustomUser = get_user_model()


@login_required
def team(request):
    """
    Team page – shows every employee card with the correct **active-project count**.
    A Team Leader (TL) must count every project where he/she is:
        • a regular team member   OR
        • a team leader (even if NOT added as a regular member)
    """
    # Prefetch both relationships so we can count them efficiently
    queryset = TeamMember.objects.prefetch_related(
        'project_memberships',   # ← team_members many-to-many
        'led_projects'           # ← team_leaders many-to-many
    )

    team_members = []

    for member in queryset:
        # -----------------------------------------------------------------
        # 1. PROJECT COUNT
        # -----------------------------------------------------------------
        if member.department and member.department.name == 'Management':
            # Managers see projects where they are listed in `manager_name`
            project_count = Project.objects.filter(
                manager_name=member.full_name,
                status__in=['Planning', 'In Progress', 'Review']
            ).count()
        else:
            # Everyone else (including TLs) – union of two relationships
            member_projects = member.project_memberships.filter(
                status__in=['Planning', 'In Progress', 'Review']
            )
            leader_projects = member.led_projects.filter(
                status__in=['Planning', 'In Progress', 'Review']
            )
            # `|` = UNION, `.distinct()` removes duplicates when a TL is also a member
            project_count = (member_projects | leader_projects).distinct().count()

        member.project_count = project_count

        # -----------------------------------------------------------------
        # 2. PENDING TASK COUNT (non-management only)
        # -----------------------------------------------------------------
        if not (member.department and member.department.name == 'Management'):
            member.pending_count = Todo.objects.filter(
                assignee=member.full_name,
                status__in=['todo', 'inprogress']
            ).count()
        else:
            member.pending_count = None

        # Determine Active/Inactive based on persisted `status` field.
        # Admin selections should always drive the displayed status.
        try:
            member.is_active_status = (str(member.status).lower() == 'active')
        except Exception:
            member.is_active_status = False

        team_members.append(member)

    # -----------------------------------------------------------------
    # 3. GLOBAL STATS
    # -----------------------------------------------------------------
    total_projects = Project.objects.filter(
        status__in=['Planning', 'In Progress', 'Review']
    ).count()
    distinct_departments = TeamMember.objects.values('department') \
        .exclude(department__isnull=True).distinct().count()
    departments = Department.objects.all().order_by('name')

    # -----------------------------------------------------------------
    # 4. CURRENT USER CONTEXT (designation, TL badge, permissions …)
    # -----------------------------------------------------------------
    designation = 'N/A'
    is_management = False
    is_team_leader = False
    team_member_obj = None

    if request.user.is_authenticated:
        # Try reverse OneToOne safely; accessing request.user.team_member can raise
        # RelatedObjectDoesNotExist when no TeamMember is linked. Use try/except.
        try:
            team_member_obj = request.user.team_member
        except Exception:
            team_member_obj = None

        if team_member_obj:
            designation = team_member_obj.designation
            is_management = team_member_obj.department and team_member_obj.department.name == 'Management'
            is_team_leader = team_member_obj.is_team_leader
        else:
            # 2. Exact username match
            try:
                team_member_obj = TeamMember.objects.get(username=request.user.username)
                designation = team_member_obj.designation
                is_management = team_member_obj.department and team_member_obj.department.name == 'Management'
                is_team_leader = team_member_obj.is_team_leader
            except TeamMember.DoesNotExist:
                # 3. Fuzzy full-name match (fallback)
                try:
                    full_name = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.username
                    team_member_obj = TeamMember.objects.get(
                        Q(full_name__icontains=request.user.username) |
                        Q(full_name__icontains=full_name)
                    )
                    designation = team_member_obj.designation
                    is_management = team_member_obj.department and team_member_obj.department.name == 'Management'
                    is_team_leader = team_member_obj.is_team_leader

                    # Auto-link the user for future logins
                    team_member_obj.user = request.user
                    team_member_obj.username = request.user.username
                    team_member_obj.save()
                except (TeamMember.DoesNotExist, TeamMember.MultipleObjectsReturned):
                    pass

    # -----------------------------------------------------------------
    # 5. NOTIFICATIONS
    # -----------------------------------------------------------------
    notifications = Notification.objects.filter(
        recipient=request.user, is_read=False
    ).order_by('-created_at')[:10]
    notification_count = Notification.objects.filter(recipient=request.user, is_read=False).count()

    # -----------------------------------------------------------------
    # 6. RENDER
    # -----------------------------------------------------------------
    return render(
        request,
        'team.html',
        {
            'team_members': team_members,
            'total_projects': total_projects,
            'distinct_departments': distinct_departments,
            'departments': departments,
            'designation': designation,
            'is_management': is_management,
            'is_team_leader': is_team_leader,
            'notifications': notifications,
            'notification_count': notification_count,
        },
    )

@login_required
def create_team_member(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        password1 = request.POST.get('password1')
        password2 = request.POST.get('password2')
        designation = request.POST.get('designation')
        employee_id = request.POST.get('employee_id')
        department = request.POST.get('department')
        is_team_leader_str = request.POST.get('is_team_leader')
        is_team_leader = is_team_leader_str == 'True'
        status = request.POST.get('is_active_status')

        if not all([username, email, first_name, last_name, password1, password2, designation, employee_id]):
            messages.error(request, 'Please fill all required fields.')
            return redirect('team:team')

        if password1 != password2:
            messages.error(request, 'Passwords do not match.')
            return redirect('team:team')

        if CustomUser.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists.')
            return redirect('team:team')

        if CustomUser.objects.filter(email=email).exists():
            messages.error(request, 'Email already exists.')
            return redirect('team:team')

        if TeamMember.objects.filter(employee_id=employee_id).exists():
            messages.error(request, 'Employee ID already exists.')
            return redirect('team:team')

        try:
            user = CustomUser.objects.create_user(
                username=username,
                email=email,
                password=password1,
                first_name=first_name,
                last_name=last_name,
                is_team_leader=is_team_leader
            )
            full_name = f"{first_name} {last_name}".strip()
            
            # Get department object if provided
            department_obj = None
            if department:
                try:
                    department_obj = Department.objects.get(id=department)
                except Department.DoesNotExist:
                    pass
            
            TeamMember.objects.create(
                user=user,
                username=username,
                full_name=full_name,
                employee_id=employee_id,
                designation=designation,
                department=department_obj,
                created_by=request.user,
                is_team_leader=is_team_leader,
                status='Active' if status == 'True' else 'Inactive',
                plain_password=password1
            )
            messages.success(request, 'Team member added successfully!')
            return redirect('team:team')
        except Exception as e:
            messages.error(request, f'Error adding team member: {str(e)}')
            return redirect('team:team')

    return redirect('team:team')

@login_required
def update_team_member(request, pk):
    member = get_object_or_404(TeamMember, pk=pk)
    user = member.user
    if not user:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': 'No associated user found.'}, status=400)
        messages.error(request, 'No associated user found.')
        return redirect('team:team')
    if request.method == 'POST':
        # If fields are omitted in the POST (e.g., editing only status),
        # fallback to current values so the update can proceed.
        first_name = request.POST.get('first_name') or (user.first_name if user else '')
        last_name = request.POST.get('last_name') or (user.last_name if user else '')
        email = request.POST.get('email') or (user.email if user else '')
        password1 = request.POST.get('password1')
        password2 = request.POST.get('password2')
        designation = request.POST.get('designation') or member.designation
        employee_id = request.POST.get('employee_id') or member.employee_id
        department = request.POST.get('department')
        is_team_leader_str = request.POST.get('is_team_leader')
        is_team_leader = is_team_leader_str == 'True'

        # No hard validation here — missing values were filled from existing
        # records above so an admin may choose to update only status safely.

        # Check email uniqueness
        if email and email != user.email:
            if CustomUser.objects.filter(email=email).exclude(id=user.id).exists():
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'error': 'Email already exists.'}, status=400)
                messages.error(request, 'Email already exists.')
                return redirect('team:team')
            user.email = email

        # Check employee_id uniqueness
        if employee_id != member.employee_id:
            if TeamMember.objects.filter(employee_id=employee_id).exclude(id=member.id).exists():
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'error': 'Employee ID already exists.'}, status=400)
                messages.error(request, 'Employee ID already exists.')
                return redirect('team:team')

        # Handle password
        if password1 and password2:
            if password1 != password2:
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'success': False, 'error': 'Passwords do not match.'}, status=400)
                messages.error(request, 'Passwords do not match.')
                return redirect('team:team')
            user.set_password(password1)
            member.plain_password = password1

        try:
            user.first_name = first_name
            user.last_name = last_name
            user.is_team_leader = is_team_leader
            user.save()

            # Get department object if provided
            department_obj = None
            if department:
                try:
                    department_obj = Department.objects.get(id=department)
                except Department.DoesNotExist:
                    pass

            member.full_name = f"{first_name} {last_name}".strip()
            member.designation = designation
            member.employee_id = employee_id
            member.department = department_obj
            member.is_team_leader = is_team_leader
            status = request.POST.get('is_active_status')
            member.status = 'Active' if status == 'True' else 'Inactive'
            member.save()
            # If this is an AJAX request from the Edit form, return JSON so the
            # client can update the card in-place without a full page reload.
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': True, 'member_id': member.id, 'status': member.status})

            messages.success(request, 'Team member updated successfully!')
            return redirect('team:team')
        except Exception as e:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'error': str(e)}, status=500)
            messages.error(request, f'Error updating team member: {str(e)}')
            return redirect('team:team')

    return redirect('team:team')

@login_required
def delete_team_member(request, pk):
    member = get_object_or_404(TeamMember, pk=pk)
    if member.user:
        member.user.delete()
    else:
        member.delete()
    messages.success(request, 'Team member deleted successfully!')
    return redirect('team:team')


# ============================================================================
# DEPARTMENT API ENDPOINTS
# ============================================================================

@login_required
@require_http_methods(["GET"])
def list_departments(request):
    """
    API endpoint to list all departments.
    Returns JSON array of department objects.
    """
    departments = Department.objects.all().order_by('name')
    data = [{'id': dept.id, 'name': dept.name} for dept in departments]
    return JsonResponse({'departments': data}, safe=False)


@login_required
@require_http_methods(["POST"])
def create_department(request):
    """
    API endpoint to create a new department.
    Only management users can create departments.
    """
    # Check if user is management
    try:
        team_member = request.user.team_member
        if not (team_member.department and team_member.department.name == 'Management'):
            return JsonResponse({'error': 'Permission denied. Only management users can create departments.'}, status=403)
    except:
        return JsonResponse({'error': 'Permission denied.'}, status=403)
    
    try:
        data = json.loads(request.body)
        name = data.get('name', '').strip()
        
        if not name:
            return JsonResponse({'error': 'Department name is required.'}, status=400)
        
        # Check if department already exists
        if Department.objects.filter(name__iexact=name).exists():
            return JsonResponse({'error': 'Department with this name already exists.'}, status=400)
        
        # Create department
        department = Department.objects.create(
            name=name,
            created_by=request.user
        )
        
        return JsonResponse({
            'success': True,
            'department': {
                'id': department.id,
                'name': department.name
            }
        }, status=201)
    
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data.'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
@require_http_methods(["PUT", "PATCH"])
def update_department(request, pk):
    """
    API endpoint to update an existing department.
    Only management users can update departments.
    """
    # Check if user is management
    try:
        team_member = request.user.team_member
        if not (team_member.department and team_member.department.name == 'Management'):
            return JsonResponse({'error': 'Permission denied. Only management users can update departments.'}, status=403)
    except:
        return JsonResponse({'error': 'Permission denied.'}, status=403)
    
    department = get_object_or_404(Department, pk=pk)
    
    try:
        data = json.loads(request.body)
        name = data.get('name', '').strip()
        
        if not name:
            return JsonResponse({'error': 'Department name is required.'}, status=400)
        
        # Check if another department with this name exists
        if Department.objects.filter(name__iexact=name).exclude(pk=pk).exists():
            return JsonResponse({'error': 'Department with this name already exists.'}, status=400)
        
        department.name = name
        department.save()
        
        return JsonResponse({
            'success': True,
            'department': {
                'id': department.id,
                'name': department.name
            }
        })
    
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data.'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST", "DELETE"])
def delete_department(request, pk):
    """
    API endpoint to delete a department.
    Only management users can delete departments.
    """
    # Check if user is management
    try:
        team_member = request.user.team_member
        if not (team_member.department and team_member.department.name == 'Management'):
            return JsonResponse({'error': 'Permission denied. Only management users can delete departments.'}, status=403)
    except:
        return JsonResponse({'error': 'Permission denied.'}, status=403)
    
    department = get_object_or_404(Department, pk=pk)
    
    # Check if department is in use
    if department.team_members.exists():
        return JsonResponse({
            'error': f'Cannot delete department "{department.name}" because it has {department.team_members.count()} team member(s) assigned to it.'
        }, status=400)
    
    try:
        department_name = department.name
        department.delete()
        return JsonResponse({
            'success': True,
            'message': f'Department "{department_name}" deleted successfully.'
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)