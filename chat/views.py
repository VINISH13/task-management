from django.shortcuts import render, get_object_or_404, redirect

from .models import ChatRoom, Message


def chat_home(request):
    rooms = ChatRoom.objects.all()

    return render(
        request,
        "chat.html",
        {
            "rooms": rooms
        }
    )


from django.shortcuts import render, get_object_or_404, redirect
from .models import ChatRoom, Message


def chat_room(request, room_id):

    room = get_object_or_404(
        ChatRoom,
        id=room_id
    )

    if request.method == "POST":

        content = request.POST.get("content")

        if content:

            Message.objects.create(
                room=room,
                sender=request.user,
                content=content
            )

        return redirect(
            "chat_room",
            room_id=room.id
        )

    messages = Message.objects.filter(
        room=room
    ).order_by("created_at")

    return render(
        request,
        "chat_room.html",
        {
            "room": room,
            "messages": messages
        }
    )