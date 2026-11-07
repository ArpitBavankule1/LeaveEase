"""
leaves/urls.py
==============
URL routes for the leaves app.
"""

from django.urls import path
from . import views

app_name = 'leaves'

urlpatterns = [
    # Student actions
    path('apply/', views.apply_leave, name='apply_leave'),
    path('my-applications/', views.my_applications, name='my_applications'),

    # Detail, Tracking & Review
    path('application/<int:pk>/', views.application_detail, name='application_detail'),
    path('application/<int:pk>/review/', views.review_application, name='review_application'),

    # Secure document view
    path('document/<int:doc_id>/', views.view_document, name='view_document'),

    # Role specific dashboards & queues
    path('mentor/dashboard/', views.mentor_dashboard_view, name='mentor_dashboard'),
    path('class-teacher/dashboard/', views.class_teacher_dashboard_view, name='class_teacher_dashboard'),
    path('hod/dashboard/', views.hod_dashboard_view, name='hod_dashboard'),
]
