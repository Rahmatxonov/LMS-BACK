from rest_framework import serializers
from .models import *
from django.db.models import Sum

class BranchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        fields = '__all__'

class CourseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Course
        fields = '__all__'

class LessonDaySerializer(serializers.ModelSerializer):
    class Meta:
        model = LessonDay
        fields = '__all__'

class GroupSerializer(serializers.ModelSerializer):
    students_count = serializers.IntegerField(source='students.count', read_only=True)
    lesson_days = serializers.PrimaryKeyRelatedField(
        queryset=LessonDay.objects.all(),
        many=True,
        allow_empty=False,
    )

    class Meta:
        model = Group
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['branch_name'] = instance.branch.name if getattr(instance, 'branch', None) else None
        data['course_name'] = instance.course.name if getattr(instance, 'course', None) else None
        data['teacher_name'] = f"{instance.teacher.first_name} {instance.teacher.last_name}".strip() if getattr(instance, 'teacher', None) else None
        data['lesson_day_details'] = LessonDaySerializer(instance.lesson_days.all(), many=True).data
        return data

class StudentSerializer(serializers.ModelSerializer):
    total_paid = serializers.SerializerMethodField()
    debt = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = '__all__'

    def get_total_paid(self, obj):
        total = Payment.objects.filter(student=obj).aggregate(Sum('amount'))['amount__sum'] or 0
        return float(total)

    def get_debt(self, obj):
        total_paid = Payment.objects.filter(student=obj).aggregate(Sum('amount'))['amount__sum'] or 0
        course_price = obj.group.course.price if getattr(obj, 'group', None) and getattr(obj.group, 'course', None) else 0
        debt = max(0, course_price - total_paid)
        return float(debt)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['group_name'] = instance.group.name if getattr(instance, 'group', None) else None
        return data

    def update(self, instance, validated_data):
        student = super().update(instance, validated_data)
        if student.user:
            user = student.user
            user.first_name = student.first_name
            user.last_name = student.last_name
            if student.email:
                user.email = student.email
            user.save()
        return student

class PaymentSerializer(serializers.ModelSerializer):
    debt = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Payment
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['student_name'] = f"{instance.student.first_name} {instance.student.last_name}".strip() if getattr(instance, 'student', None) else None
        return data

    def create(self, validated_data):
        student = validated_data['student']
        amount = validated_data['amount']
        
        total_paid = Payment.objects.filter(student=student).aggregate(Sum('amount'))['amount__sum'] or 0
        total_paid += amount
        
        course_price = student.group.course.price
        debt = course_price - total_paid
        if debt <= 0:
            debt = 0
            student.payment_status = True
        else:
            student.payment_status = False
        student.save()
            
        validated_data['debt'] = debt
        return super().create(validated_data)

class AttendanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attendance
        fields = '__all__'

    def validate(self, attrs):
        group = attrs.get('group') or getattr(self.instance, 'group', None)
        date_value = attrs.get('date') or getattr(self.instance, 'date', None)
        if group and date_value and not group.lesson_days.filter(weekday=date_value.weekday()).exists():
            raise serializers.ValidationError({
                'date': "Bu sana guruhning dars kuniga to'g'ri kelmaydi."
            })
        status = attrs.get('status', getattr(self.instance, 'status', None))
        excuse_reason = attrs.get('excuse_reason', None)
        if status != 'excused':
            attrs['excuse_reason'] = None
        elif status == 'excused' and not excuse_reason:
            raise serializers.ValidationError({'excuse_reason': "Sababli yo'q uchun sabab kiritish shart."})
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['student_name'] = f"{instance.student.first_name} {instance.student.last_name}".strip() if getattr(instance, 'student', None) else None
        data['group_name'] = instance.group.name if getattr(instance, 'group', None) else None
        return data

class NewsSerializer(serializers.ModelSerializer):
    class Meta:
        model = News
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Remove language-specific fields
        for lang in ['uz', 'ru', 'en']:
            data.pop(f'title_{lang}', None)
            data.pop(f'description_{lang}', None)
        return data


class LibrarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Library
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['course_name'] = instance.course.name if getattr(instance, 'course', None) else None
        # Remove language-specific fields
        for lang in ['uz', 'ru', 'en']:
            data.pop(f'title_{lang}', None)
        return data


class RescheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = LessonReschedule
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['group_name'] = instance.group.name if getattr(instance, 'group', None) else None
        return data

class StaffSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(source='user.first_name', required=False)
    last_name = serializers.CharField(source='user.last_name', required=False)
    email = serializers.EmailField(source='user.email', required=False)
    phone = serializers.CharField(source='user.phone', required=False)
    role = serializers.IntegerField(source='user.role', required=False)

    class Meta:
        model = Staff
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['course_name'] = instance.course.name if getattr(instance, 'course', None) else None
        data['branch_names'] = [b.name for b in instance.branches.all()]
        return data

    def update(self, instance, validated_data):
        user_data = validated_data.pop('user', None)
        if user_data:
            user = instance.user
            for attr, value in user_data.items():
                setattr(user, attr, value)
            user.save()
        if instance.user.role != 4:
            validated_data['course'] = None
        return super().update(instance, validated_data)

class StaffCreateSerializer(serializers.Serializer):
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    email = serializers.EmailField()
    phone = serializers.CharField(required=False, default="")
    password = serializers.CharField(write_only=True)
    role = serializers.ChoiceField(choices=[(2, "Admin"), (3, "Accountant"), (4, "Teacher")])
    branches = serializers.PrimaryKeyRelatedField(queryset=Branch.objects.all(), many=True)
    course = serializers.PrimaryKeyRelatedField(queryset=Course.objects.all(), required=False, allow_null=True)
    salary_percentage = serializers.IntegerField(required=False, default=0)
    salary_type = serializers.ChoiceField(choices=[('percent', 'Percentage'), ('fixed', 'Fixed')], required=False, default='percent')
    fixed_salary = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, default=0.00)

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Ushbu email manzili allaqachon ro'yxatdan o'tgan.")
        return value

    def validate(self, attrs):
        if attrs['role'] != 4:
            attrs['course'] = None
        return attrs

    def create(self, validated_data):
        branches = validated_data.pop('branches')
        course = validated_data.pop('course', None)
        salary_percentage = validated_data.pop('salary_percentage', 0)
        salary_type = validated_data.pop('salary_type', 'percent')
        fixed_salary = validated_data.pop('fixed_salary', 0.00)
        phone = validated_data.pop('phone', '')
        
        user = User.objects.create_user(
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            phone=phone,
            role=validated_data['role'],
            is_staff=True
        )
        staff = Staff.objects.create(
            user=user, 
            course=course, 
            salary_percentage=salary_percentage,
            salary_type=salary_type,
            fixed_salary=fixed_salary
        )
        staff.branches.set(branches)
        return staff

    def to_representation(self, instance):
        return StaffSerializer(instance, context=self.context).data

class StudentCreateSerializer(serializers.Serializer):
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    middle_name = serializers.CharField(required=False, default="")
    email = serializers.EmailField()
    pnfl = serializers.CharField(max_length=14)
    phone = serializers.CharField(max_length=20)
    group = serializers.PrimaryKeyRelatedField(queryset=Group.objects.all())

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Ushbu email manzili allaqachon ro'yxatdan o'tgan.")
        return value

    def validate_pnfl(self, value):
        if Student.objects.filter(pnfl=value).exists():
            raise serializers.ValidationError("Ushbu PNFL allaqachon ro'yxatdan o'tgan.")
        return value

    def create(self, validated_data):
        user = User.objects.create_user(
            email=validated_data['email'],
            password=validated_data['pnfl'], # PNFL as password
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            role=5 # Student role
        )
        student = Student.objects.create(
            user=user,
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            middle_name=validated_data.get('middle_name', ""),
            email=validated_data['email'],
            pnfl=validated_data['pnfl'],
            phone=validated_data['phone'],
            group=validated_data['group']
        )
        return student

    def to_representation(self, instance):
        return StudentSerializer(instance, context=self.context).data

class HomeworkSerializer(serializers.ModelSerializer):
    class Meta:
        model = Homework
        fields = '__all__'

class HomeworkSubmissionSerializer(serializers.ModelSerializer):
    homework = serializers.PrimaryKeyRelatedField(read_only=True)
    student = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = HomeworkSubmission
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['student_name'] = f"{instance.student.first_name} {instance.student.last_name}".strip() if getattr(instance, 'student', None) else None
        return data

class VideoLessonSerializer(serializers.ModelSerializer):
    class Meta:
        model = VideoLesson
        fields = '__all__'

class ExamSerializer(serializers.ModelSerializer):
    class Meta:
        model = Exam
        fields = '__all__'

class ExamResultSerializer(serializers.ModelSerializer):
    exam = serializers.PrimaryKeyRelatedField(read_only=True)
    student = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = ExamResult
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['exam_name'] = instance.exam.title if getattr(instance, 'exam', None) else None
        data['student_name'] = f"{instance.student.first_name} {instance.student.last_name}".strip()
        return data

class StaffSalaryBreakdownSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()

    class Meta:
        model = StaffSalaryBreakdown
        fields = '__all__'

    def get_student_name(self, obj):
        return f"{obj.student.first_name} {obj.student.last_name}"

class StaffMonthlySalarySerializer(serializers.ModelSerializer):
    staff_name = serializers.SerializerMethodField()
    staff_role = serializers.SerializerMethodField()
    salary_type = serializers.SerializerMethodField()
    salary_percentage = serializers.SerializerMethodField()
    breakdowns = StaffSalaryBreakdownSerializer(many=True, read_only=True)

    class Meta:
        model = StaffMonthlySalary
        fields = '__all__'

    def get_staff_name(self, obj):
        return f"{obj.staff_member.first_name} {obj.staff_member.last_name}"
        
    def get_staff_role(self, obj):
        return obj.staff_member.role
        
    def get_salary_type(self, obj):
        from core.models import Staff
        staff = Staff.objects.filter(user=obj.staff_member).first()
        return staff.salary_type if staff else None
        
    def get_salary_percentage(self, obj):
        from core.models import Staff
        staff = Staff.objects.filter(user=obj.staff_member).first()
        return staff.salary_percentage if staff else None

class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = '__all__'

class LessonRescheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = LessonReschedule
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['group_name'] = instance.group.name if getattr(instance, 'group', None) else None
        data['teacher_name'] = f"{instance.group.teacher.first_name} {instance.group.teacher.last_name}".strip() if getattr(instance.group, 'teacher', None) else "Ustoz"
        data['branch_id'] = instance.group.branch.id if getattr(instance.group, 'branch', None) else None
        return data


class ActivityLogSerializer(serializers.ModelSerializer):
    role_display = serializers.SerializerMethodField()
    action_display = serializers.SerializerMethodField()

    class Meta:
        model = ActivityLog
        fields = [
            'id', 'user', 'user_full_name', 'user_role', 'role_display',
            'action', 'action_display', 'model_name', 'object_id',
            'description', 'timestamp',
        ]

    def get_role_display(self, obj):
        return ActivityLog.ROLE_MAP.get(obj.user_role, "Noma'lum")

    def get_action_display(self, obj):
        return dict(ActivityLog.ACTION_CHOICES).get(obj.action, obj.action)
