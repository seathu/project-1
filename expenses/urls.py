from django.urls import path
from django.contrib.auth.views import LogoutView
from . import views

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.CustomLoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('', views.dashboard, name='dashboard'),
    path('member/<int:member_id>/', views.member_expenses, name='member_expenses'),
    path('member/<int:member_id>/remove/', views.remove_member, name='remove_member'),
    path('group/<int:group_id>/summary/', views.group_summary, name='group_summary'),
    path('group/<int:group_id>/add-member/', views.add_member, name='add_member'),
    path('group/<int:group_id>/delete/', views.delete_group, name='delete_group'),
    path('settlement/<int:settlement_id>/submit/', views.submit_payment, name='submit_payment'),
    path('transaction/<int:transaction_id>/verify/', views.verify_payment, name='verify_payment'),
    path('expense/<int:expense_id>/edit/', views.edit_expense, name='edit_expense'),
    path('expense/<int:expense_id>/delete/', views.delete_expense, name='delete_expense'),
    path('group/<int:group_id>/history/', views.payment_history, name='payment_history'),
]
