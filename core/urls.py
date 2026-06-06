from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import *

router = DefaultRouter()


# Admin
router.register(r'branches', BranchViewSet, basename='branch')
router.register(r'staffs', StaffViewSet, basename='staff')
router.register(r'courses', CourseViewSet, basename='course')
router.register(r'lesson-days', LessonDayViewSet, basename='lesson-day')

# Shared
router.register(r'groups', GroupViewSet, basename='group')
router.register(r'students', StudentViewSet, basename='student')
router.register(r'attendances', AttendanceViewSet, basename='attendance')

# Teacher
router.register(r'teacher/homeworks', TeacherHomeworkViewSet, basename='teacher-homework')
router.register(r'teacher/submissions', TeacherSubmissionViewSet, basename='teacher-submission')
router.register(r'teacher/exams', TeacherExamViewSet, basename='teacher-exam')
router.register(r'teacher/videos', TeacherVideoViewSet, basename='teacher-video')

# Student
router.register(r'student/homeworks', StudentHomeworkViewSet, basename='student-homework')
router.register(r'student/submissions', StudentSubmissionViewSet, basename='student-submission')
router.register(r'student/exams', StudentExamViewSet, basename='student-exam')
router.register(r'student/videos', StudentVideoViewSet, basename='student-video')
router.register(r'student/exam-results', StudentExamResultViewSet, basename='student-exam-result')
router.register(r'student/profile', StudentProfileViewSet, basename='student-profile')


# General
router.register(r'library', LibraryViewSet, basename='library')
router.register(r'news', NewsViewSet, basename='news')

# Accountant
router.register(r'accountant/salaries', StaffSalaryViewSet, basename='accountant-salary')

# Notifications
router.register(r'notifications', NotificationViewSet, basename='notification')

# Reschedules
router.register(r'reschedules', LessonRescheduleViewSet, basename='reschedule')

urlpatterns = [
    path('', include(router.urls)),
    path('stats/', StatsView.as_view(), name='stats'),
    path('activity-logs/', ActivityLogListView.as_view(), name='activity-logs'),
]


