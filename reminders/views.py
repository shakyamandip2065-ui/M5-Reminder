
import random
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from .models import Task, PasswordOTP


# REGISTER
def register(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")

        if not username or not email or not password:
            messages.error(request, "Please fill in all fields.")
            return render(request, "reminders/register.html")

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
            return render(request, "reminders/register.html")

        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, "Email already registered.")
            return render(request, "reminders/register.html")

        User.objects.create_user(
            username=username,
            email=email,
            password=password
        )

        messages.success(request, "Account created successfully. Please log in.")
        return redirect("login")

    return render(request, "reminders/register.html")


# LOGIN
def user_login(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:
            login(request, user)
            return redirect("dashboard")

        messages.error(request, "Invalid username or password.")

    return render(request, "reminders/login.html")


# LOGOUT
@login_required
def logout_view(request):
    logout(request)
    return redirect("login")


# DASHBOARD
@login_required
def dashboard(request):
    tasks = Task.objects.filter(user=request.user).order_by("due_at")

    total_tasks = tasks.count()
    completed_tasks = tasks.filter(completed=True).count()
    pending_tasks = tasks.filter(completed=False).count()

    context = {
        "tasks": tasks,
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "pending_tasks": pending_tasks,
    }

    return render(request, "reminders/dashboard.html", context)


# ADD TASK
@login_required
def add_task(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        description = request.POST.get("description", "")
        due_at = request.POST.get("due_at")
        priority = request.POST.get("priority", "Medium")

        if title and due_at:
            Task.objects.create(
                user=request.user,
                title=title,
                description=description,
                due_at=due_at,
                priority=priority
            )

            messages.success(request, "Task added successfully.")
            return redirect("dashboard")

        messages.error(request, "Please enter a title and due date.")

    return render(request, "reminders/task_form.html")


# EDIT TASK
@login_required
def edit_task(request, task_id):
    task = get_object_or_404(
        Task,
        id=task_id,
        user=request.user
    )

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        description = request.POST.get("description", "")
        due_at = request.POST.get("due_at")
        priority = request.POST.get("priority", "Medium")

        if title and due_at:
            task.title = title
            task.description = description
            task.due_at = due_at
            task.priority = priority
            task.save()

            messages.success(request, "Task updated successfully.")
            return redirect("dashboard")

        messages.error(request, "Please enter a title and due date.")

    return render(
        request,
        "reminders/task_form.html",
        {"task": task}
    )


# COMPLETE TASK
@login_required
def complete_task(request, task_id):
    task = get_object_or_404(
        Task,
        id=task_id,
        user=request.user
    )

    if request.method == "POST":
        task.completed = not task.completed
        task.save()

    return redirect("dashboard")


# DELETE TASK
@login_required
def delete_task(request, task_id):
    task = get_object_or_404(
        Task,
        id=task_id,
        user=request.user
    )

    if request.method == "POST":
        task.delete()
        messages.success(request, "Task deleted successfully.")

    return redirect("dashboard")


# FORGOT PASSWORD
def forgot_password(request):
    if request.method == "POST":
        email = request.POST.get("email", "").strip()

        user = User.objects.filter(email__iexact=email).first()

        if not user:
            messages.error(request, "No account found with this email.")
            return render(request, "reminders/forgot_password.html")

        code = str(random.SystemRandom().randint(100000, 999999))

        PasswordOTP.objects.filter(
            user=user,
            used=False
        ).update(used=True)

        otp = PasswordOTP.objects.create(
            user=user,
            code_hash=make_password(code),
            expires_at=timezone.now() + timedelta(minutes=5)
        )

        try:
            send_mail(
                subject="M5 Reminder - Password Reset OTP",
                message=(
                    f"Hello {user.username},\n\n"
                    f"Your password reset code is: {code}\n\n"
                    "This code expires in 5 minutes.\n"
                    "If you did not request this, ignore this email."
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False
            )

            request.session["reset_user_id"] = user.id
            request.session["otp_id"] = otp.id

            return redirect("verify_otp")

        except Exception as e:
            print("OTP EMAIL ERROR:", repr(e))

            otp.used = True
            otp.save()

            messages.error(
                request,
                "Email could not be sent. Check Terminal for the exact error."
            )

    return render(request, "reminders/forgot_password.html")


# VERIFY OTP
def verify_otp(request):
    user_id = request.session.get("reset_user_id")
    otp_id = request.session.get("otp_id")

    if not user_id or not otp_id:
        messages.error(request, "Please request a new OTP.")
        return redirect("forgot_password")

    otp = PasswordOTP.objects.filter(
        id=otp_id,
        user_id=user_id,
        used=False
    ).first()

    if not otp or timezone.now() > otp.expires_at:
        messages.error(request, "OTP expired. Please request a new one.")
        return redirect("forgot_password")

    if request.method == "POST":
        code = request.POST.get("otp", "").strip()

        if otp.attempts >= 5:
            otp.used = True
            otp.save()
            messages.error(request, "Too many attempts. Request a new OTP.")
            return redirect("forgot_password")

        otp.attempts += 1
        otp.save()

        if check_password(code, otp.code_hash):
            request.session["otp_verified"] = True
            return redirect("reset_password")

        messages.error(request, "Incorrect OTP. Please try again.")

    return render(request, "reminders/verify_otp.html")


# RESET PASSWORD
def reset_password(request):
    if not request.session.get("otp_verified"):
        messages.error(request, "Please verify your OTP first.")
        return redirect("forgot_password")

    user_id = request.session.get("reset_user_id")
    otp_id = request.session.get("otp_id")

    otp = PasswordOTP.objects.filter(
        id=otp_id,
        user_id=user_id,
        used=False
    ).first()

    if not otp or timezone.now() > otp.expires_at:
        messages.error(request, "OTP expired. Request a new one.")
        return redirect("forgot_password")

    user = get_object_or_404(User, id=user_id)

    if request.method == "POST":
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")

        if len(password) < 8:
            messages.error(request, "Password must be at least 8 characters.")
        elif password != confirm_password:
            messages.error(request, "Passwords do not match.")
        else:
            user.set_password(password)
            user.save()

            otp.used = True
            otp.save()

            request.session.pop("reset_user_id", None)
            request.session.pop("otp_id", None)
            request.session.pop("otp_verified", None)

            messages.success(
                request,
                "Password changed successfully. Please log in."
            )
            return redirect("login")

    return render(request, "reminders/reset_password.html")
