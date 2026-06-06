from django.db import models
from django.utils import timezone
from authentication.models import User

class Branch(models.Model):
    name = models.CharField(max_length=255)
    address = models.TextField()
    phone = models.CharField(max_length=20)

    def __str__(self):
        return self.name

class Course(models.Model):
    name = models.CharField(max_length=255)
    duration_month = models.IntegerField()
    price = models.DecimalField(max_digits=12, decimal_places=2)
    syllabus_file = models.FileField(upload_to='syllabus/', null=True, blank=True)

    def __str__(self):
        return self.name

class LessonDay(models.Model):
    WEEKDAY_CHOICES = (
        (0, 'Dushanba'),
        (1, 'Seshanba'),
        (2, 'Chorshanba'),
        (3, 'Payshanba'),
        (4, 'Juma'),
        (5, 'Shanba'),
        (6, 'Yakshanba'),
    )

    name = models.CharField(max_length=20)
    weekday = models.PositiveSmallIntegerField(choices=WEEKDAY_CHOICES, unique=True)

    class Meta:
        ordering = ['weekday']

    def __str__(self):
        return self.name

class Staff(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    branches = models.ManyToManyField(Branch, related_name='staffs')
    course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, blank=True) # Ustoz fani
    salary_percentage = models.IntegerField(default=0) # O'quvchi to'lovidan olinadigan foiz (masalan 50%)
    salary_type = models.CharField(max_length=20, choices=[('percent', 'Percentage'), ('fixed', 'Fixed')], default='percent')
    fixed_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)

    def __str__(self):
        return f"{self.user.first_name} {self.user.last_name}".strip() or str(self.user.email)

class Group(models.Model):
    name = models.CharField(max_length=100)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    teacher = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, limit_choices_to={'role': 4})
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    lesson_days = models.ManyToManyField(LessonDay, related_name='groups')

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        old_start = None
        old_end = None
        if not is_new:
            try:
                orig = Group.objects.get(pk=self.pk)
                old_start = orig.start_time
                old_end = orig.end_time
            except Group.DoesNotExist:
                pass
        
        super().save(*args, **kwargs)

        if not is_new and self.start_time and self.end_time and (old_start != self.start_time or old_end != self.end_time):
            Notification.objects.create(
                group=self,
                title="Dars soati vaqti o'zgardi",
                message=f"Dars soati yangilandi. Yangi vaqt: {self.start_time.strftime('%H:%M')} - {self.end_time.strftime('%H:%M')} (eski vaqt: {old_start.strftime('%H:%M') if old_start else ''} - {old_end.strftime('%H:%M') if old_end else ''})"
            )

class Student(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True, related_name='student_profile')
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100)
    pnfl = models.CharField(max_length=14, unique=True)
    phone = models.CharField(max_length=20)
    email = models.EmailField(unique=True, null=True, blank=True)
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='students')

    payment_status = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.first_name} {self.last_name} {self.middle_name}".strip()

class Payment(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    debt = models.DecimalField(max_digits=12, decimal_places=2)
    paid_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=20, choices=[('paid', 'Paid'), ('unpaid', 'Unpaid')])

    def __str__(self):
        return f"To'lov: {self.student} - {self.amount}"

class Attendance(models.Model):
    STATUS_CHOICES = [
        ('present', 'Darsda bor'),
        ('absent', 'Sababsiz yo\'q'),
        ('excused', 'Sababli yo\'q'),
    ]
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    group = models.ForeignKey(Group, on_delete=models.CASCADE)
    date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='absent')
    excuse_reason = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"{self.student} - {self.date} ({self.status})"

class Library(models.Model):
    title = models.CharField(max_length=255)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    pdf_file = models.FileField(upload_to='books/')

    def __str__(self):
        return self.title

class News(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField()
    image = models.ImageField(upload_to='news/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

class LessonReschedule(models.Model): # Qoldirilgan/Ko'chirilgan darslar
    group = models.ForeignKey(Group, on_delete=models.CASCADE)
    reason = models.TextField()
    original_date = models.DateField()
    new_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=[('missed', 'Qoldirilgan'), ('moved', 'Ko\'chirilgan'), ('done', 'O\'tib berilgan')])

    def __str__(self):
        return f"{self.group.name} ({self.get_status_display()})"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        old_status = None
        if not is_new:
            try:
                orig = LessonReschedule.objects.get(pk=self.pk)
                old_status = orig.status
            except LessonReschedule.DoesNotExist:
                pass

        super().save(*args, **kwargs)

        if is_new or old_status != self.status:
            status_display = self.get_status_display()
            msg = f"Dars {self.original_date} sanasidan"
            if self.new_date:
                msg += f" {self.new_date} sanasiga ko'chirildi ({self.reason})."
            else:
                msg += f" qoldirildi ({self.reason})."

            if self.status == 'done':
                msg = f"Qoldirilgan dars (aslida {self.original_date} kungi) o'tib berildi ({self.reason})."

            Notification.objects.create(
                group=self.group,
                title=f"Dars holati o'zgardi: {status_display}",
                message=msg
            )

class Homework(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='homeworks')
    title = models.CharField(max_length=255)
    description = models.TextField()
    file = models.FileField(upload_to='homeworks/', null=True, blank=True)
    deadline = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

class HomeworkSubmission(models.Model):
    homework = models.ForeignKey(Homework, on_delete=models.CASCADE, related_name='submissions')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='homework_submissions')
    file = models.FileField(upload_to='submissions/')
    description = models.TextField(null=True, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    score = models.IntegerField(null=True, blank=True)
    teacher_comment = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"{self.student} - {self.homework}"

class VideoLesson(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='videos')
    title = models.CharField(max_length=255)
    description = models.TextField()
    video_file = models.FileField(upload_to='videos/', null=True, blank=True)
    video_url = models.URLField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

class Exam(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='exams')
    title = models.CharField(max_length=255)
    description = models.TextField()
    file = models.FileField(upload_to='exams/', null=True, blank=True)
    deadline = models.DateTimeField()
    max_score = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

class ExamResult(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='results')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='exam_results')
    file = models.FileField(upload_to='exam_submissions/', null=True, blank=True)
    score = models.IntegerField(null=True, blank=True)
    teacher_comment = models.TextField(null=True, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.student} - {self.exam}"

class StaffMonthlySalary(models.Model):
    staff_member = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'role__in': [2, 3, 4]}, related_name='monthly_salaries')
    year = models.IntegerField()
    month = models.IntegerField()
    total_students = models.IntegerField(default=0)
    total_payments = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    calculated_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    status = models.CharField(max_length=20, choices=[('pending', 'Pending'), ('paid', 'Paid')], default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('staff_member', 'year', 'month')
        verbose_name = "Staff Monthly Salary"
        verbose_name_plural = "Staff Monthly Salaries"

    def __str__(self):
        return f"{self.staff_member.first_name} {self.staff_member.last_name} - {self.year}/{self.month}: {self.calculated_salary}"

class StaffSalaryBreakdown(models.Model):
    monthly_salary = models.ForeignKey(StaffMonthlySalary, on_delete=models.CASCADE, related_name='breakdowns')
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    absences = models.IntegerField(default=0)
    payments_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    salary_share = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    status = models.CharField(max_length=20, choices=[('counted', 'Counted'), ('rolled_over', 'Rolled Over')], default='counted')

    def __str__(self):
        return f"{self.student} - {self.status}"

class Notification(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=255)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.group.name} - {self.title}"


class ActivityLog(models.Model):
    ACTION_CHOICES = [
        ('create', "Yaratdi"),
        ('update', "O'zgartirdi"),
        ('delete', "O'chirdi"),
        ('payment', "To'lov"),
        ('attendance', "Davomat"),
        ('salary', "Maosh"),
        ('login', "Tizimga kirdi"),
        ('other', "Boshqa"),
    ]

    ROLE_MAP = {
        1: 'Superadmin',
        2: 'Admin',
        3: "Buxgalter",
        4: "O'qituvchi",
        5: "Talaba",
    }

    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='activity_logs'
    )
    user_full_name = models.CharField(max_length=255, blank=True)
    user_role = models.IntegerField(null=True, blank=True)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES, default='other')
    model_name = models.CharField(max_length=100, blank=True)
    object_id = models.IntegerField(null=True, blank=True)
    description = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = "Activity Log"
        verbose_name_plural = "Activity Logs"

    def __str__(self):
        return f"{self.user_full_name} — {self.action} ({self.timestamp.strftime('%Y-%m-%d %H:%M')})"
