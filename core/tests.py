from django.test import TestCase
from datetime import datetime, time, date, timezone
from authentication.models import User
from core.models import Branch, Course, Staff, Group, LessonDay, Student, Payment, Attendance, Exam, ExamResult, StaffMonthlySalary, StaffSalaryBreakdown

class StaffSalaryTestCase(TestCase):
    def setUp(self):
        # 1. Create users
        self.superadmin = User.objects.create_superuser(email="admin@test.com", password="password")
        self.teacher_user = User.objects.create_user(email="teacher@test.com", password="password", first_name="Teacher", last_name="One", role=4)
        self.admin_user = User.objects.create_user(email="admin_staff@test.com", password="password", first_name="AdminStaff", last_name="One", role=2)
        self.student_user = User.objects.create_user(email="student@test.com", password="password", first_name="Student", last_name="One", role=5)

        # 2. Create Branch and Course
        self.branch = Branch.objects.create(name="Branch A", address="Address A", phone="123456")
        self.course = Course.objects.create(name="Python", duration_month=3, price=1000000.00)

        # 3. Create Staff profiles
        # Teacher (50% salary percentage, salary_type = percent)
        self.staff_teacher = Staff.objects.create(user=self.teacher_user, course=self.course, salary_percentage=50, salary_type='percent')
        self.staff_teacher.branches.add(self.branch)

        # Admin (Fixed salary: 5,000,000 UZS)
        self.staff_admin = Staff.objects.create(user=self.admin_user, salary_type='fixed', fixed_salary=5000000.00)
        self.staff_admin.branches.add(self.branch)

        # 4. Create Group
        self.group = Group.objects.create(
            name="Group 1",
            branch=self.branch,
            course=self.course,
            teacher=self.teacher_user,
            start_time=time(18, 0),
            end_time=time(20, 0)
        )

        # 5. Create Student
        self.student = Student.objects.create(
            user=self.student_user,
            first_name="Student",
            last_name="One",
            middle_name="M",
            pnfl="12345678901234",
            phone="998991234567",
            email="student@test.com",
            group=self.group
        )

    def test_percent_salary_calculation_with_normal_attendance(self):
        # Student has < 4 absences (e.g. 2 absences) in May 2026
        # Student paid 1,000,000 UZS in May 2026
        
        # Create payment
        payment = Payment.objects.create(
            student=self.student,
            amount=1000000.00,
            debt=0.00,
            status='paid'
        )
        payment.paid_at = datetime(2026, 5, 10, 12, 0, tzinfo=timezone.utc)
        payment.save()

        # Add 2 absences in May 2026
        Attendance.objects.create(student=self.student, group=self.group, date=date(2026, 5, 5), status='absent')
        Attendance.objects.create(student=self.student, group=self.group, date=date(2026, 5, 12), status='absent')

        # Call ViewSet calculation method logic
        from core.views import StaffSalaryViewSet
        viewset = StaffSalaryViewSet()
        results = viewset._calculate_salaries_for_period(2026, 5)

        # Find teacher result in the list
        teacher_result = next(r for r in results if r['staff_id'] == self.teacher_user.id)
        self.assertEqual(teacher_result['salary_type'], 'percent')
        self.assertEqual(teacher_result['total_payments'], 1000000.00)
        self.assertEqual(teacher_result['calculated_salary'], 500000.00) # 50% of 1,000,000
        self.assertEqual(len(teacher_result['breakdowns']), 1)
        breakdown = teacher_result['breakdowns'][0]
        self.assertEqual(breakdown['status'], 'counted')

    def test_percent_salary_calculation_with_high_absences_rollover(self):
        # Student has >= 4 absences (e.g. 4 absences) in May 2026
        # Student paid 1,000,000 UZS in May 2026
        # So payment should roll over to June 2026, and teacher salary for May should be 0.
        
        payment = Payment.objects.create(
            student=self.student,
            amount=1000000.00,
            debt=0.00,
            status='paid'
        )
        payment.paid_at = datetime(2026, 5, 10, 12, 0, tzinfo=timezone.utc)
        payment.save()

        # Add 4 absences in May 2026
        for d in [5, 12, 19, 26]:
            Attendance.objects.create(student=self.student, group=self.group, date=date(2026, 5, d), status='absent')

        from core.views import StaffSalaryViewSet
        viewset = StaffSalaryViewSet()
        
        # May 2026 calculation
        results_may = viewset._calculate_salaries_for_period(2026, 5)
        teacher_may = next(r for r in results_may if r['staff_id'] == self.teacher_user.id)
        self.assertEqual(teacher_may['total_payments'], 0.00)
        self.assertEqual(teacher_may['calculated_salary'], 0.00)
        self.assertEqual(teacher_may['breakdowns'][0]['status'], 'rolled_over')

        # June 2026 calculation (student has 0 absences in June)
        results_june = viewset._calculate_salaries_for_period(2026, 6)
        teacher_june = next(r for r in results_june if r['staff_id'] == self.teacher_user.id)
        self.assertEqual(teacher_june['total_payments'], 1000000.00)
        self.assertEqual(teacher_june['calculated_salary'], 500000.00)
        self.assertEqual(teacher_june['breakdowns'][0]['status'], 'counted')

    def test_fixed_salary_calculation(self):
        # Admin has fixed salary of 5,000,000 UZS. It should be 5,000,000 regardless of students/payments.
        from core.views import StaffSalaryViewSet
        viewset = StaffSalaryViewSet()
        results = viewset._calculate_salaries_for_period(2026, 5)

        admin_result = next(r for r in results if r['staff_id'] == self.admin_user.id)
        self.assertEqual(admin_result['salary_type'], 'fixed')
        self.assertEqual(admin_result['calculated_salary'], 5000000.00)
        self.assertEqual(admin_result['total_students'], 0)
        self.assertEqual(len(admin_result['breakdowns']), 0)

    def test_notification_creation_on_group_and_reschedule_change(self):
        from core.models import Notification, LessonReschedule
        # 1. Test change in group start_time/end_time triggers notification
        self.group.start_time = time(9, 0)
        self.group.end_time = time(11, 0)
        self.group.save()

        notifications = Notification.objects.filter(group=self.group)
        self.assertTrue(notifications.filter(title="Dars soati vaqti o'zgardi").exists())

        # 2. Test creation of LessonReschedule triggers notification
        reschedule = LessonReschedule.objects.create(
            group=self.group,
            reason="Bayram munosabati bilan",
            original_date=date(2026, 5, 25),
            new_date=date(2026, 5, 26),
            status='moved'
        )
        
        self.assertTrue(Notification.objects.filter(group=self.group, title="Dars holati o'zgardi: Ko'chirilgan").exists())

    def test_unique_email_and_pnfl_validation(self):
        from core.serializers import StaffCreateSerializer, StudentCreateSerializer
        # 1. Staff duplicate email
        staff_data = {
            "first_name": "New",
            "last_name": "Staff",
            "email": self.teacher_user.email,
            "password": "password",
            "role": 2,
            "branches": [self.branch.id]
        }
        serializer = StaffCreateSerializer(data=staff_data)
        self.assertFalse(serializer.is_valid())
        self.assertIn("email", serializer.errors)

        # 2. Student duplicate email
        student_data = {
            "first_name": "New",
            "last_name": "Student",
            "email": self.student_user.email,
            "pnfl": "99999999999999",
            "phone": "998997776655",
            "group": self.group.id
        }
        serializer_student = StudentCreateSerializer(data=student_data)
        self.assertFalse(serializer_student.is_valid())
        self.assertIn("email", serializer_student.errors)

        # 3. Student duplicate pnfl
        student_data_pnfl = {
            "first_name": "New",
            "last_name": "Student",
            "email": "newstudent@test.com",
            "pnfl": self.student.pnfl,
            "phone": "998997776655",
            "group": self.group.id
        }
        serializer_student_pnfl = StudentCreateSerializer(data=student_data_pnfl)
        self.assertFalse(serializer_student_pnfl.is_valid())
        self.assertIn("pnfl", serializer_student_pnfl.errors)

    def test_staff_creation_api_success(self):
        from rest_framework.test import APIClient
        client = APIClient()
        client.force_authenticate(user=self.superadmin)
        
        staff_data = {
            "first_name": "Vali",
            "last_name": "Aliyev",
            "email": "vali@test.com",
            "password": "password123",
            "role": 4,
            "branches": [self.branch.id],
            "salary_percentage": 45,
            "salary_type": "percent"
        }
        response = client.post("/api/v1/core/staffs/", staff_data, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["first_name"], "Vali")
        self.assertEqual(response.data["email"], "vali@test.com")
        self.assertTrue(User.objects.get(email="vali@test.com").is_staff)

    def test_admin_can_read_staff_but_cannot_modify_staff(self):
        from rest_framework.test import APIClient
        client = APIClient()
        client.force_authenticate(user=self.admin_user)

        branch_response = client.get("/api/v1/core/branches/")
        course_response = client.get("/api/v1/core/courses/")
        staff_list_response = client.get("/api/v1/core/staffs/")
        staff_create_response = client.post("/api/v1/core/staffs/", {
            "first_name": "Blocked",
            "last_name": "Admin",
            "email": "blocked-admin@test.com",
            "password": "password123",
            "role": 4,
            "branches": [self.branch.id],
        }, format="json")

        self.assertEqual(branch_response.status_code, 200)
        self.assertEqual(course_response.status_code, 200)
        self.assertEqual(staff_list_response.status_code, 200)
        self.assertEqual(staff_create_response.status_code, 403)

    def test_admin_without_staff_profile_can_access_groups(self):
        from rest_framework.test import APIClient
        admin_without_profile = User.objects.create_user(
            email="admin_without_profile@test.com",
            password="password",
            first_name="Admin",
            last_name="NoProfile",
            role=2,
        )
        client = APIClient()
        client.force_authenticate(user=admin_without_profile)

        response = client.get("/api/v1/core/groups/")

        self.assertEqual(response.status_code, 200)

    def test_teacher_can_view_own_group_exam_results(self):
        from datetime import timedelta
        from django.utils import timezone as django_timezone
        from rest_framework.test import APIClient

        exam = Exam.objects.create(
            group=self.group,
            title="Python Exam",
            description="Final",
            deadline=django_timezone.now() + timedelta(days=1),
            max_score=100,
        )
        ExamResult.objects.create(exam=exam, student=self.student, score=95)

        other_teacher = User.objects.create_user(
            email="other_teacher@test.com",
            password="password",
            first_name="Other",
            last_name="Teacher",
            role=4,
        )
        other_group = Group.objects.create(
            name="Other Group",
            branch=self.branch,
            course=self.course,
            teacher=other_teacher,
            start_time=time(10, 0),
            end_time=time(12, 0),
        )
        other_student_user = User.objects.create_user(
            email="other_student@test.com",
            password="password",
            first_name="Other",
            last_name="Student",
            role=5,
        )
        other_student = Student.objects.create(
            user=other_student_user,
            first_name="Other",
            last_name="Student",
            middle_name="M",
            pnfl="11111111111111",
            phone="998991111111",
            email="other_student@test.com",
            group=other_group,
        )
        other_exam = Exam.objects.create(
            group=other_group,
            title="Other Exam",
            description="Final",
            deadline=django_timezone.now() + timedelta(days=1),
            max_score=100,
        )
        ExamResult.objects.create(exam=other_exam, student=other_student, score=70)

        client = APIClient()
        client.force_authenticate(user=self.teacher_user)
        response = client.get("/api/v1/core/student/exam-results/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["score"], 95)

    def test_attendance_requires_group_lesson_day(self):
        from core.serializers import AttendanceSerializer

        monday = LessonDay.objects.get(weekday=0)
        self.group.lesson_days.add(monday)

        lesson_day_attendance = AttendanceSerializer(data={
            "student": self.student.id,
            "group": self.group.id,
            "date": date(2026, 5, 4),
            "status": "present",
        })
        self.assertTrue(lesson_day_attendance.is_valid(), lesson_day_attendance.errors)

        off_day_attendance = AttendanceSerializer(data={
            "student": self.student.id,
            "group": self.group.id,
            "date": date(2026, 5, 5),
            "status": "absent",
        })
        self.assertFalse(off_day_attendance.is_valid())
        self.assertIn("date", off_day_attendance.errors)

    def test_excused_attendance_requires_reason(self):
        from core.serializers import AttendanceSerializer

        monday = LessonDay.objects.get(weekday=0)
        self.group.lesson_days.add(monday)

        # Excused without reason - should fail
        no_reason = AttendanceSerializer(data={
            "student": self.student.id,
            "group": self.group.id,
            "date": date(2026, 5, 4),
            "status": "excused",
        })
        self.assertFalse(no_reason.is_valid())
        self.assertIn("excuse_reason", no_reason.errors)

        # Excused with reason - should pass
        with_reason = AttendanceSerializer(data={
            "student": self.student.id,
            "group": self.group.id,
            "date": date(2026, 5, 4),
            "status": "excused",
            "excuse_reason": "Kasalligi",
        })
        self.assertTrue(with_reason.is_valid(), with_reason.errors)
