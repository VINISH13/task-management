from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.contrib.auth.decorators import login_required
from .models import UserActivity
import json


@csrf_exempt
@login_required
def update_activity(request):

    if request.method != "POST":
        return JsonResponse({"error": "POST only"}, status=400)

    data = json.loads(request.body)

    status = data.get("status")

    try:
        team_member = request.user.team_member
    except:
        return JsonResponse({"error": "TeamMember not found"}, status=404)

    today = timezone.now().date()

    activity, created = UserActivity.objects.get_or_create(
        team_member=team_member,
        date=today
    )

    now = timezone.now()

   
    # Calculate elapsed time from last update. If the gap is large it likely
    # indicates the system/browser was offline or closed; do NOT add that
    # downtime to active/idle counters. We only accumulate small elapsed
    # increments (heartbeats) to avoid over-counting.
    if activity.last_activity:
        elapsed = int((now - activity.last_activity).total_seconds())

        # If elapsed is very large (system was likely off / agent offline),
        # ignore it so downtime is not counted. Threshold is configurable;
        # here we treat gaps > 5 minutes as downtime and do not accumulate.
        DOWNTIME_THRESHOLD = 300  # seconds
        if elapsed > DOWNTIME_THRESHOLD:
            elapsed = 0
        else:
            # For normal gaps, cap per-call increment to 30s to avoid spikes
            elapsed = min(elapsed, 30)

        if elapsed > 0:
            if activity.status == "active":
                activity.active_seconds += elapsed
            elif activity.status == "idle":
                activity.idle_seconds += elapsed

    activity.status = status
    activity.last_activity = now

    activity.save()

    return JsonResponse({
        "success": True,
        "status": status,
        "active_seconds": activity.active_seconds,
        "idle_seconds": activity.idle_seconds
    })