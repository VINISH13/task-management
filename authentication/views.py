from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout
from django.contrib import messages
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.decorators import login_required
from django.urls import reverse_lazy
from django.contrib.auth.views import PasswordResetView
from django.views.decorators.csrf import csrf_exempt

@csrf_exempt
def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                return redirect('dashboard:index')
            else:
                messages.error(request, 'Invalid username or password.')
        else:
            for error in form.errors.values():
                messages.error(request, error.as_text().lstrip('* '))
    else:
        form = AuthenticationForm()
    return render(request, 'authentication/login.html', {'form': form})

def logout_view(request):
    logout(request)
    return redirect('authentication:login')

@login_required
def profile_settings(request):
    if request.method == 'POST':
        form = PasswordChangeForm(user=request.user, data=request.POST)
        if form.is_valid():
            user = form.save()
            # Log the user out after password change
            logout(request)
            # Set session variable to trigger popup
            request.session['password_changed'] = True
            return redirect('authentication:login')
        else:
            for error in form.errors.values():
                messages.error(request, error.as_text().lstrip('* '))
    else:
        form = PasswordChangeForm(user=request.user)

    return render(request, 'authentication/profile_settings.html', {
        'form': form,
    })

class CustomPasswordResetView(PasswordResetView):
    template_name = 'authentication/password_reset.html'
    success_url = reverse_lazy('password_reset_done')