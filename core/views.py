from rest_framework import viewsets, status, filters, permissions
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Min, Sum, Q
from django.db import transaction
from django.utils import timezone
from rest_framework.views import APIView
from .models import *
from .serializers import *
from .permissions import IsSuperAdmin, IsAdminUser, IsSuperAdminOrAdmin, IsTeacher, IsStudent, IsSuperAdminOrAdminOrReadOnly, IsAccountantOrAdminOrSuperAdmin
from drf_yasg import openapi
from rest_framework.decorators import action
from django.utils.decorators import method_decorator


def _log(user, action, model_name, obj_id, description):
    """Xodim harakatini ActivityLog ga yozadi."""
    try:
        full_name = f"{user.first_name} {user.last_name}".strip() or getattr(user, 'email', '') or str(user.id)
        ActivityLog.objects.create(
            user=user,
            user_full_name=full_name,
            user_role=user.role,
            action=action,
            model_name=model_name,
            object_id=obj_id,
            description=description,
        )
    except Exception:
        pass  # Logging xatosi asosiy jarayonni to'xtatmasin


@swagger_auto_schema(tags=['0. Stats (Dashboard)'])
class StatsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        now = timezone.now()
        this_month = now.month
        this_year = now.year

        # --- SUPERADMIN ---
        if user.role == 1:
            branches = Branch.objects.all()
            groups = Group.objects.all()
            students = Student.objects.all()
            teachers = User.objects.filter(role=4)
            total_paid = Payment.objects.filter(status='paid').aggregate(s=Sum('amount'))['s'] or 0
            total_debt = Payment.objects.filter(status='unpaid').aggregate(s=Sum('amount'))['s'] or 0
            debtors = Student.objects.filter(payment_status=False).count()
            branch_stats = []
            for b in branches:
                b_groups = groups.filter(branch=b)
                b_students = students.filter(group__branch=b)
                b_staff = Staff.objects.filter(branches=b)
                branch_stats.append({
                    'id': b.id, 'name': b.name, 'address': b.address,
                    'group_count': b_groups.count(),
                    'student_count': b_students.count(),
                    'staff_count': b_staff.count(),
                })
            return Response({
                'total_branches': branches.count(),
                'total_groups': groups.count(),
                'total_students': students.count(),
                'total_teachers': teachers.count(),
                'total_paid': float(total_paid),
                'total_debt': float(total_debt),
                'debtors': debtors,
                'branch_stats': branch_stats,
            })

        # --- ADMIN ---
        elif user.role == 2:
            branches = Branch.objects.all()
            groups = Group.objects.all()
            students = Student.objects.all()
            teachers = User.objects.filter(role=4)
            debtors = students.filter(payment_status=False).count()
            monthly_paid = Payment.objects.filter(
                student__in=students, status='paid',
                paid_at__year=this_year, paid_at__month=this_month
            ).aggregate(s=Sum('amount'))['s'] or 0
            recent_payments = Payment.objects.filter(
                student__in=students, status='paid'
            ).select_related('student').order_by('-paid_at')[:5]
            today_groups = groups.filter(
                lesson_days__weekday=now.weekday()
            ).select_related('teacher').distinct()[:5]
            return Response({
                'total_students': students.count(),
                'total_teachers': teachers.count(),
                'monthly_payments': float(monthly_paid),
                'debtors': debtors,
                'recent_payments': [
                    {
                        'student_name': f"{p.student.first_name} {p.student.last_name}",
                        'amount': float(p.amount),
                        'status': p.status,
                        'paid_at': p.paid_at,
                    } for p in recent_payments
                ],
                'today_groups': [
                    {
                        'name': g.name,
                        'start_time': str(g.start_time) if g.start_time else '',
                        'end_time': str(g.end_time) if g.end_time else '',
                        'teacher_name': f"{g.teacher.first_name} {g.teacher.last_name}".strip() if g.teacher else '',
                    } for g in today_groups
                ],
            })

        # --- ACCOUNTANT ---
        elif user.role == 3:
            students = Student.objects.all()
            debtors = students.filter(payment_status=False).count()
            monthly_paid = Payment.objects.filter(
                status='paid', paid_at__year=this_year, paid_at__month=this_month
            ).aggregate(s=Sum('amount'))['s'] or 0
            total_debt = Payment.objects.filter(status='unpaid').aggregate(s=Sum('amount'))['s'] or 0
            monthly_salaries = StaffMonthlySalary.objects.filter(
                year=this_year, month=this_month
            ).aggregate(s=Sum('calculated_salary'))['s'] or 0
            return Response({
                'monthly_payments': float(monthly_paid),
                'monthly_salary': float(monthly_salaries),
                'debtors': debtors,
                'total_debt': float(total_debt),
            })

        # --- TEACHER ---
        elif user.role == 4:
            groups = Group.objects.filter(teacher=user)
            students = Student.objects.filter(group__in=groups)
            homeworks = Homework.objects.filter(group__in=groups)
            pending_submissions = HomeworkSubmission.objects.filter(
                homework__in=homeworks, score__isnull=True
            ).count()
            total_attendance = Attendance.objects.filter(group__in=groups)
            present_count = total_attendance.filter(status='present').count()
            total_count = total_attendance.count()
            attendance_pct = round(present_count / total_count * 100) if total_count > 0 else 0
            today_groups = groups.filter(lesson_days__weekday=now.weekday()).distinct()
            return Response({
                'total_groups': groups.count(),
                'total_students': students.count(),
                'total_homeworks': homeworks.count(),
                'pending_submissions': pending_submissions,
                'attendance_percentage': attendance_pct,
                'today_groups': [
                    {
                        'name': g.name,
                        'start_time': str(g.start_time) if g.start_time else '',
                        'end_time': str(g.end_time) if g.end_time else '',
                    } for g in today_groups
                ],
            })

        # --- STUDENT ---
        elif user.role == 5:
            try:
                student = Student.objects.get(user=user)
            except Student.DoesNotExist:
                return Response({'error': 'Talaba profili topilmadi'}, status=404)

            homeworks = Homework.objects.filter(group=student.group)
            submitted_ids = HomeworkSubmission.objects.filter(student=student).values_list('homework_id', flat=True)
            pending_homeworks = homeworks.exclude(id__in=submitted_ids).count()
            exam_results = ExamResult.objects.filter(student=student)
            avg_score = exam_results.aggregate(avg=Sum('score'))['avg'] or 0
            count = exam_results.count()
            avg_score = round(avg_score / count, 1) if count > 0 else 0
            attendance = Attendance.objects.filter(student=student)
            present = attendance.filter(status='present').count()
            total = attendance.count()
            attendance_pct = round(present / total * 100) if total > 0 else 0
            total_paid = Payment.objects.filter(student=student, status='paid').aggregate(s=Sum('amount'))['s'] or 0
            return Response({
                'group_name': student.group.name if student.group else '',
                'pending_homeworks': pending_homeworks,
                'average_score': avg_score,
                'attendance_percentage': attendance_pct,
                'total_paid': float(total_paid),
                'debt': float(student.group.course.price - total_paid) if student.group and student.group.course else 0,
            })

        return Response({'detail': 'Role not supported'}, status=400)

# --- Admin Panel Views ---

def get_admin_branches(user):
    staff = Staff.objects.filter(user=user).first()
    if staff:
        return staff.branches.all()
    return Branch.objects.all()

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
class BranchViewSet(viewsets.ModelViewSet):
    queryset = Branch.objects.all()
    serializer_class = BranchSerializer
    permission_classes = [IsAccountantOrAdminOrSuperAdmin]

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
class StaffViewSet(viewsets.ModelViewSet):
    queryset = Staff.objects.all()

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [IsSuperAdminOrAdmin()]
        return [IsSuperAdmin()]

    def get_serializer_class(self):
        if self.action in ['create']:
            return StaffCreateSerializer
        return StaffSerializer

    def perform_create(self, serializer):
        instance = serializer.save()
        role_name = ActivityLog.ROLE_MAP.get(instance.user.role, 'Xodim')
        name = f"{instance.user.first_name} {instance.user.last_name}".strip()
        _log(self.request.user, 'create', 'Staff', instance.pk,
             f"Yangi {role_name} qo'shildi: {name}")

    def perform_update(self, serializer):
        instance = serializer.save()
        name = f"{instance.user.first_name} {instance.user.last_name}".strip()
        _log(self.request.user, 'update', 'Staff', instance.pk,
             f"Xodim ma'lumotlari o'zgartirildi: {name}")

    def perform_destroy(self, instance):
        name = f"{instance.user.first_name} {instance.user.last_name}".strip()
        _log(self.request.user, 'delete', 'Staff', instance.pk,
             f"Xodim o'chirildi: {name}")
        super().perform_destroy(instance)

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['1. Admin Panel']))
class CourseViewSet(viewsets.ModelViewSet):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    permission_classes = [IsAccountantOrAdminOrSuperAdmin]

class LessonDayViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = LessonDay.objects.all()
    serializer_class = LessonDaySerializer
    permission_classes = [permissions.IsAuthenticated]

# --- Shared / Role-Filtered Views ---

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
class GroupViewSet(viewsets.ModelViewSet):
    serializer_class = GroupSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['branch', 'course']

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [(IsAccountantOrAdminOrSuperAdmin | IsTeacher | IsStudent)()]
        return [(IsAccountantOrAdminOrSuperAdmin | IsTeacher)()]

    def get_queryset(self):
        user = self.request.user
        if user.role == 4:
            return Group.objects.filter(teacher=user)
        elif user.role == 5:
            return Group.objects.filter(students__user=user)
        return Group.objects.all()

    def perform_create(self, serializer):
        instance = serializer.save()
        _log(self.request.user, 'create', 'Group', instance.pk,
             f"Yangi guruh qo'shildi: '{instance.name}' ({instance.branch.name if instance.branch else ''})")

    def perform_update(self, serializer):
        instance = serializer.save()
        _log(self.request.user, 'update', 'Group', instance.pk,
             f"Guruh o'zgartirildi: '{instance.name}'")

    def perform_destroy(self, instance):
        name = instance.name
        _log(self.request.user, 'delete', 'Group', instance.pk,
             f"Guruh o'chirildi: '{name}'")
        super().perform_destroy(instance)

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
class StudentViewSet(viewsets.ModelViewSet):
    def get_permissions(self):
        if self.action == 'pay' and self.request.method == 'GET':
            return [(IsAccountantOrAdminOrSuperAdmin | IsTeacher | IsStudent)()]
        if self.action == 'retrieve':
            return [(IsAccountantOrAdminOrSuperAdmin | IsTeacher | IsStudent)()]
        return [(IsAccountantOrAdminOrSuperAdmin | IsTeacher)()]

    def get_serializer_class(self):
        if self.action in ['create']:
            return StudentCreateSerializer
        return StudentSerializer

    def get_queryset(self):
        user = self.request.user
        if user.role == 4:
            return Student.objects.filter(group__teacher=user)
        elif user.role == 5:
            return Student.objects.filter(user=user)
        return Student.objects.all()

    def perform_create(self, serializer):
        instance = serializer.save()
        name = f"{instance.first_name} {instance.last_name}".strip()
        _log(self.request.user, 'create', 'Student', instance.pk,
             f"Yangi o'quvchi qo'shildi: {name} ({instance.group.name if instance.group else ''} guruhi)")

    def perform_update(self, serializer):
        instance = serializer.save()
        name = f"{instance.first_name} {instance.last_name}".strip()
        _log(self.request.user, 'update', 'Student', instance.pk,
             f"O'quvchi ma'lumotlari o'zgartirildi: {name}")

    def perform_destroy(self, instance):
        name = f"{instance.first_name} {instance.last_name}".strip()
        _log(self.request.user, 'delete', 'Student', instance.pk,
             f"O'quvchi o'chirildi: {name}")
        super().perform_destroy(instance)

    @swagger_auto_schema(
        method='post',
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'amount': openapi.Schema(type=openapi.TYPE_NUMBER, description='T\'lov miqdori'),
                'status': openapi.Schema(type=openapi.TYPE_STRING, description='Holati (paid, unpaid)')
            }
        ),
        responses={200: PaymentSerializer},
        tags=['2. Shared (Umumiy)']
    )
    @action(detail=True, methods=['post', 'get'], url_path='pay')
    def pay(self, request, pk=None):
        student = self.get_object()
        if request.method == 'GET':
            payments = Payment.objects.filter(student=student).order_by('-paid_at')
            # Support month/year filtering via query params
            year = request.query_params.get('year')
            month = request.query_params.get('month')
            if year and month:
                try:
                    payments = payments.filter(
                        paid_at__year=int(year),
                        paid_at__month=int(month)
                    )
                except (ValueError, TypeError):
                    pass
            serializer = PaymentSerializer(payments, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        serializer_data = {
            'student': student.id,
            'amount': request.data.get('amount'),
            'status': request.data.get('status', 'paid')
        }
        year = request.data.get('year')
        month = request.data.get('month')
        if year and month:
            try:
                import datetime
                now = timezone.now()
                # If it matches current month and year, keep exact current time.
                # Otherwise, construct 1st day of the selected month/year.
                if int(year) == now.year and int(month) == now.month:
                    serializer_data['paid_at'] = now
                else:
                    serializer_data['paid_at'] = timezone.make_aware(
                        datetime.datetime(int(year), int(month), 1, 12, 0, 0)
                    )
            except Exception:
                pass

        serializer = PaymentSerializer(data=serializer_data)
        if serializer.is_valid():
            payment = serializer.save()
            student_name = f"{student.first_name} {student.last_name}".strip()
            amount = request.data.get('amount', 0)
            _log(request.user, 'payment', 'Payment', payment.id,
                 f"To'lov qabul qilindi: {student_name} — {amount:,} so'm")
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['2. Shared (Umumiy)']))
class AttendanceViewSet(viewsets.ModelViewSet):
    serializer_class = AttendanceSerializer
    permission_classes = [IsAccountantOrAdminOrSuperAdmin | IsTeacher | IsStudent]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['date', 'group']

    def get_queryset(self):
        user = self.request.user
        if user.role == 4:
            return Attendance.objects.filter(group__teacher=user)
        elif user.role == 5:
            return Attendance.objects.filter(student__user=user)
        return Attendance.objects.all()

    def _check_lesson_active(self, group):
        """Dars hozir davom etayotganligini tekshiradi (start_time <= now <= end_time)."""
        import datetime
        now_time = timezone.localtime(timezone.now()).time()
        now_weekday = timezone.localtime(timezone.now()).weekday()
        # Guruhning dars kunlari tekshiriladi
        if not group.lesson_days.filter(weekday=now_weekday).exists():
            return False, "Bugun ushbu guruhning dars kuni emas."
        # Vaqt oralig'i tekshiriladi
        if not group.start_time or not group.end_time:
            # Vaqt belgilanmagan bo'lsa ruxsat beriladi
            return True, None
        if group.start_time <= now_time <= group.end_time:
            return True, None
        return False, f"Davomat faqat dars vaqtida ({group.start_time.strftime('%H:%M')} – {group.end_time.strftime('%H:%M')}) o'zgartirilishi mumkin."

    def create(self, request, *args, **kwargs):
        # Vaqt cheklovini faqat teacher uchun qo'llamiz
        if request.user.role == 4:
            group_id = request.data.get('group')
            if group_id:
                try:
                    group = Group.objects.get(pk=group_id)
                    ok, msg = self._check_lesson_active(group)
                    if not ok:
                        return Response({'detail': msg}, status=status.HTTP_403_FORBIDDEN)
                except Group.DoesNotExist:
                    pass
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        if request.user.role == 4:
            instance = self.get_object()
            ok, msg = self._check_lesson_active(instance.group)
            if not ok:
                return Response({'detail': msg}, status=status.HTTP_403_FORBIDDEN)
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        if request.user.role == 4:
            instance = self.get_object()
            ok, msg = self._check_lesson_active(instance.group)
            if not ok:
                return Response({'detail': msg}, status=status.HTTP_403_FORBIDDEN)
        return super().partial_update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        if request.user.role == 4:
            instance = self.get_object()
            ok, msg = self._check_lesson_active(instance.group)
            if not ok:
                return Response({'detail': msg}, status=status.HTTP_403_FORBIDDEN)
        return super().destroy(request, *args, **kwargs)

# --- Teacher Views ---

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
class TeacherHomeworkViewSet(viewsets.ModelViewSet):
    serializer_class = HomeworkSerializer
    permission_classes = [IsTeacher]

    def get_queryset(self):
        return Homework.objects.filter(group__teacher=self.request.user)

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
class TeacherSubmissionViewSet(viewsets.ModelViewSet):
    serializer_class = HomeworkSubmissionSerializer
    permission_classes = [IsTeacher]

    def get_queryset(self):
        return HomeworkSubmission.objects.filter(homework__group__teacher=self.request.user)

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
class TeacherExamViewSet(viewsets.ModelViewSet):
    serializer_class = ExamSerializer
    permission_classes = [IsTeacher | IsSuperAdminOrAdmin]

    def get_queryset(self):
        user = self.request.user
        if user.role == 1 or user.role == 2:
            return Exam.objects.all()
        return Exam.objects.filter(group__teacher=user)

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['3. Teacher (Ustoz)']))
class TeacherVideoViewSet(viewsets.ModelViewSet):
    serializer_class = VideoLessonSerializer
    permission_classes = [IsTeacher]

    def get_queryset(self):
        return VideoLesson.objects.filter(group__teacher=self.request.user)

# --- Student Views ---

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['4. Student (Talaba)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['4. Student (Talaba)']))
class StudentHomeworkViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = HomeworkSerializer
    permission_classes = [IsStudent]
    filter_backends = [DjangoFilterBackend]

    def get_queryset(self):
        return Homework.objects.filter(group__students__user=self.request.user)

    @swagger_auto_schema(tags=['4. Student (Talaba)'])
    @action(detail=True, methods=['post'], url_path='submit', serializer_class=HomeworkSubmissionSerializer)
    def submit(self, request, pk=None):
        homework = self.get_object()
        student = Student.objects.get(user=request.user)
        serializer = HomeworkSubmissionSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(homework=homework, student=student)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['4. Student (Talaba)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['4. Student (Talaba)']))
class StudentSubmissionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = HomeworkSubmissionSerializer
    permission_classes = [IsStudent]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['submitted_at', 'score']

    def get_queryset(self):
        return HomeworkSubmission.objects.filter(student__user=self.request.user)

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['4. Student (Talaba)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['4. Student (Talaba)']))
class StudentExamViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ExamSerializer
    permission_classes = [IsStudent]

    def get_queryset(self):
        return Exam.objects.filter(group__students__user=self.request.user)

    @swagger_auto_schema(tags=['4. Student (Talaba)'])
    @action(detail=True, methods=['post'], url_path='submit-result', serializer_class=ExamResultSerializer)
    def submit_result(self, request, pk=None):
        exam = self.get_object()
        student = Student.objects.get(user=request.user)
        serializer = ExamResultSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(exam=exam, student=student)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['4. Student (Talaba)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['4. Student (Talaba)']))
class StudentVideoViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = VideoLessonSerializer
    permission_classes = [IsStudent]

    def get_queryset(self):
        return VideoLesson.objects.filter(group__students__user=self.request.user)

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['4. Student (Talaba)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['4. Student (Talaba)']))
class StudentExamResultViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ExamResultSerializer
    permission_classes = [IsStudent | IsTeacher | IsSuperAdminOrAdmin]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['submitted_at', 'score']

    def get_queryset(self):
        user = self.request.user
        if user.role == 1 or user.role == 2:
            return ExamResult.objects.all()
        elif user.role == 4:
            return ExamResult.objects.filter(exam__group__teacher=user)
        return ExamResult.objects.filter(student__user=user)

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['4. Student (Talaba)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['4. Student (Talaba)']))
class StudentProfileViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = StudentSerializer
    permission_classes = [IsStudent]

    def get_queryset(self):
        return Student.objects.filter(user=self.request.user)

# --- General Views (News & Library) ---

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['5. General (Yangiliklar & Kutubxona)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['5. General (Yangiliklar & Kutubxona)']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['5. General (Yangiliklar & Kutubxona)']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['5. General (Yangiliklar & Kutubxona)']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['5. General (Yangiliklar & Kutubxona)']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['5. General (Yangiliklar & Kutubxona)']))
class LibraryViewSet(viewsets.ModelViewSet):
    queryset = Library.objects.all()
    serializer_class = LibrarySerializer
    permission_classes = [IsSuperAdminOrAdminOrReadOnly]

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['5. General (Yangiliklar & Kutubxona)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['5. General (Yangiliklar & Kutubxona)']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['5. General (Yangiliklar & Kutubxona)']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['5. General (Yangiliklar & Kutubxona)']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['5. General (Yangiliklar & Kutubxona)']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['5. General (Yangiliklar & Kutubxona)']))
class NewsViewSet(viewsets.ModelViewSet):
    queryset = News.objects.all()
    serializer_class = NewsSerializer
    permission_classes = [IsSuperAdminOrAdminOrReadOnly]

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['6. Accountant (Buxgalteriya)']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['6. Accountant (Buxgalteriya)']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['6. Accountant (Buxgalteriya)']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['6. Accountant (Buxgalteriya)']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['6. Accountant (Buxgalteriya)']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['6. Accountant (Buxgalteriya)']))
class StaffSalaryViewSet(viewsets.ModelViewSet):
    queryset = StaffMonthlySalary.objects.all()
    serializer_class = StaffMonthlySalarySerializer
    permission_classes = [IsAccountantOrAdminOrSuperAdmin]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['year', 'month', 'staff_member']

    def _calculate_salaries_for_period(self, year, month):
        staff_members = User.objects.filter(role__in=[2, 3, 4])
        results = []

        for staff_member in staff_members:
            staff_profile = Staff.objects.filter(user=staff_member).first()
            if not staff_profile:
                continue

            if staff_profile.salary_type == 'fixed':
                results.append({
                    'staff_id': staff_member.id,
                    'staff_name': f"{staff_member.first_name} {staff_member.last_name}",
                    'staff_role': staff_member.role,
                    'salary_type': 'fixed',
                    'salary_percentage': 0,
                    'fixed_salary': float(staff_profile.fixed_salary),
                    'total_students': 0,
                    'total_payments': 0.0,
                    'calculated_salary': float(staff_profile.fixed_salary),
                    'breakdowns': []
                })
            else: # percent
                salary_percentage = staff_profile.salary_percentage
                groups = Group.objects.filter(teacher=staff_member)
                students = Student.objects.filter(group__in=groups)

                total_students = students.count()
                total_payments_amount = 0
                calculated_salary = 0
                student_breakdowns = []

                for student in students:
                    min_payment = Payment.objects.filter(student=student).aggregate(Min('paid_at'))['paid_at__min']
                    min_attendance = Attendance.objects.filter(student=student).aggregate(Min('date'))['date__min']
                    
                    dates = []
                    if min_payment:
                        dates.append(min_payment.date())
                    if min_attendance:
                        dates.append(min_attendance)
                        
                    if dates:
                        earliest = min(dates)
                        start_year = earliest.year
                        start_month = earliest.month
                    else:
                        start_year, start_month = year, month
                        
                    if (start_year, start_month) > (year, month):
                        start_year, start_month = year, month
                        
                    months = []
                    curr_year, curr_month = start_year, start_month
                    while (curr_year, curr_month) <= (year, month):
                        months.append((curr_year, curr_month))
                        if curr_month == 12:
                            curr_month = 1
                            curr_year += 1
                        else:
                            curr_month += 1
                            
                    rolled_over_payments = []
                    active_payments = []
                    absences_count = 0
                    
                    for y, m in months:
                        paid_in = list(Payment.objects.filter(student=student, paid_at__year=y, paid_at__month=m, status='paid'))
                        landed = paid_in + rolled_over_payments
                        absences_count = Attendance.objects.filter(student=student, date__year=y, date__month=m, status__in=['absent', 'excused']).count()
                        
                        if absences_count >= 4:
                            rolled_over_payments = landed
                            active_payments = []
                        else:
                            rolled_over_payments = []
                            active_payments = landed

                    student_payments_amount = float(sum(p.amount for p in active_payments) or 0)
                    student_salary_share = student_payments_amount * float(salary_percentage) / 100.0
                    
                    total_payments_amount += student_payments_amount
                    calculated_salary += student_salary_share
                    
                    student_breakdowns.append({
                        'student_id': student.id,
                        'student_name': f"{student.first_name} {student.last_name}",
                        'absences': absences_count,
                        'payments_amount': float(student_payments_amount),
                        'salary_share': float(student_salary_share),
                        'status': 'rolled_over' if absences_count >= 4 else 'counted'
                    })

                results.append({
                    'staff_id': staff_member.id,
                    'staff_name': f"{staff_member.first_name} {staff_member.last_name}",
                    'staff_role': staff_member.role,
                    'salary_type': 'percent',
                    'salary_percentage': float(salary_percentage),
                    'fixed_salary': 0.0,
                    'total_students': total_students,
                    'total_payments': float(total_payments_amount),
                    'calculated_salary': float(calculated_salary),
                    'breakdowns': student_breakdowns
                })

        return results

    @swagger_auto_schema(
        method='post',
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['year', 'month'],
            properties={
                'year': openapi.Schema(type=openapi.TYPE_INTEGER, description='Yil (masalan: 2026)'),
                'month': openapi.Schema(type=openapi.TYPE_INTEGER, description='Oy (masalan: 5)')
            }
        ),
        responses={200: openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT))},
        tags=['6. Accountant (Buxgalteriya)']
    )
    @action(detail=False, methods=['post'], url_path='calculate')
    def calculate(self, request):
        year = request.data.get('year')
        month = request.data.get('month')
        if not year or not month:
            return Response({'error': 'Yil va oyni kiriting (year, month).'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            year = int(year)
            month = int(month)
        except ValueError:
            return Response({'error': 'Yil va oy butun son bo\'lishi kerak.'}, status=status.HTTP_400_BAD_REQUEST)

        data = self._calculate_salaries_for_period(year, month)
        return Response(data, status=status.HTTP_200_OK)

    @swagger_auto_schema(
        method='post',
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['year', 'month'],
            properties={
                'year': openapi.Schema(type=openapi.TYPE_INTEGER, description='Yil (masalan: 2026)'),
                'month': openapi.Schema(type=openapi.TYPE_INTEGER, description='Oy (masalan: 5)')
            }
        ),
        responses={201: StaffMonthlySalarySerializer(many=True)},
        tags=['6. Accountant (Buxgalteriya)']
    )
    @action(detail=False, methods=['post'], url_path='save-report')
    @transaction.atomic
    def save_report(self, request):
        year = request.data.get('year')
        month = request.data.get('month')
        if not year or not month:
            return Response({'error': 'Yil va oyni kiriting (year, month).'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            year = int(year)
            month = int(month)
        except ValueError:
            return Response({'error': 'Yil va oy butun son bo\'lishi kerak.'}, status=status.HTTP_400_BAD_REQUEST)

        calculated_data = self._calculate_salaries_for_period(year, month)
        saved_salaries = []

        for data in calculated_data:
            staff_member = User.objects.get(id=data['staff_id'])
            
            salary_record, created = StaffMonthlySalary.objects.update_or_create(
                staff_member=staff_member,
                year=year,
                month=month,
                defaults={
                    'total_students': data['total_students'],
                    'total_payments': data['total_payments'],
                    'calculated_salary': data['calculated_salary']
                }
            )
            
            salary_record.breakdowns.all().delete()
            
            for br in data['breakdowns']:
                student = Student.objects.get(id=br['student_id'])
                StaffSalaryBreakdown.objects.create(
                    monthly_salary=salary_record,
                    student=student,
                    absences=br['absences'],
                    payments_amount=br['payments_amount'],
                    salary_share=br['salary_share'],
                    status=br['status']
                )
                
            saved_salaries.append(salary_record)

        serializer = self.get_serializer(saved_salaries, many=True)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @swagger_auto_schema(
        method='post',
        responses={200: StaffMonthlySalarySerializer},
        tags=['6. Accountant (Buxgalteriya)']
    )
    @action(detail=True, methods=['post'], url_path='pay')
    def pay_salary(self, request, pk=None):
        salary_record = self.get_object()
        salary_record.status = 'paid'
        salary_record.save()
        serializer = self.get_serializer(salary_record)
        return Response(serializer.data, status=status.HTTP_200_OK)

@method_decorator(name='list', decorator=swagger_auto_schema(
    tags=['7. Notifications (Bildirishnomalar)'],
    operation_description="Guruh ID orqali avtomatik dars soati o'zgarishi va dars qoldirilishi haqidagi bildirishnomalarni olish."
))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['7. Notifications (Bildirishnomalar)']))
class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Notification.objects.all().order_by('-created_at')
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['group']

@method_decorator(name='list', decorator=swagger_auto_schema(tags=['8. Lesson Reschedules']))
@method_decorator(name='create', decorator=swagger_auto_schema(tags=['8. Lesson Reschedules']))
@method_decorator(name='retrieve', decorator=swagger_auto_schema(tags=['8. Lesson Reschedules']))
@method_decorator(name='update', decorator=swagger_auto_schema(tags=['8. Lesson Reschedules']))
@method_decorator(name='partial_update', decorator=swagger_auto_schema(tags=['8. Lesson Reschedules']))
@method_decorator(name='destroy', decorator=swagger_auto_schema(tags=['8. Lesson Reschedules']))
class LessonRescheduleViewSet(viewsets.ModelViewSet):
    queryset = LessonReschedule.objects.all().order_by('-original_date')
    serializer_class = LessonRescheduleSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        instance = serializer.save()
        _log(self.request.user, 'other', 'LessonReschedule', instance.pk,
             f"Dars holati belgilandi: '{instance.group.name}' — {instance.get_status_display()} ({instance.original_date})")


# ─── Activity Logs View (faqat Superadmin) ──────────────────────────────────

class ActivityLogListView(APIView):
    """Barcha xodimlar harakatlari ro'yxati — faqat Superadmin uchun."""
    permission_classes = [IsSuperAdmin]

    @swagger_auto_schema(
        tags=['9. Activity Logs (Superadmin)'],
        manual_parameters=[
            openapi.Parameter('role', openapi.IN_QUERY, type=openapi.TYPE_INTEGER,
                              description='Rol filtri: 1=Superadmin, 2=Admin, 3=Buxgalter, 4=Ustoz'),
            openapi.Parameter('name', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              description='Ism bo\'yicha qidirish'),
            openapi.Parameter('date_from', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              description='Boshlanish sanasi (YYYY-MM-DD)'),
            openapi.Parameter('date_to', openapi.IN_QUERY, type=openapi.TYPE_STRING,
                              description='Tugash sanasi (YYYY-MM-DD)'),
            openapi.Parameter('page', openapi.IN_QUERY, type=openapi.TYPE_INTEGER,
                              description='Sahifa raqami'),
        ]
    )
    def get(self, request):
        logs = ActivityLog.objects.select_related('user').all()

        role = request.query_params.get('role')
        name = request.query_params.get('name', '').strip()
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        action_filter = request.query_params.get('action')

        if role:
            try:
                logs = logs.filter(user_role=int(role))
            except ValueError:
                pass
        if name:
            logs = logs.filter(user_full_name__icontains=name)
        if date_from:
            logs = logs.filter(timestamp__date__gte=date_from)
        if date_to:
            logs = logs.filter(timestamp__date__lte=date_to)
        if action_filter:
            logs = logs.filter(action=action_filter)

        page = max(int(request.query_params.get('page', 1)), 1)
        page_size = 50
        total = logs.count()
        logs_page = logs[(page - 1) * page_size: page * page_size]

        serializer = ActivityLogSerializer(logs_page, many=True)
        return Response({
            'count': total,
            'page': page,
            'page_size': page_size,
            'total_pages': max(1, (total + page_size - 1) // page_size),
            'results': serializer.data,
        })
