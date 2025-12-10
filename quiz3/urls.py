from django.urls import path
from . import views

app_name = 'quiz'
urlpatterns = [
    path('', views.home, name='home'),              # landing with categories
    path('quiz/', views.quiz_page, name='page'),    # SPA page
    path('dashboard/', views.dashboard, name='dashboard'),  # session-local dashboard
    # API
    path('api/start/', views.api_start_quiz, name='start_quiz'),
    path('api/question/<int:qid>/', views.get_question, name='get_question'),
    path('api/submit/', views.api_submit, name='submit'),
    # leaderboard / exports
    path('leaderboard/', views.leaderboard, name='leaderboard'),
    path('result/<int:result_id>/', views.view_result, name='view_result'),
    path('export/csv/<int:result_id>/', views.export_results_csv, name='export_csv'),
    path('export/pdf/<int:result_id>/', views.export_results_pdf, name='export_pdf'),
]
