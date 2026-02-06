from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.contrib import messages
from .models import Group, Member, Expense, Settlement, PaymentTransaction
from .utils import calculate_settlements
from .forms import UserRegistrationForm, ExpenseForm

def register(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Account created for {user.username}!')
            return redirect('dashboard')
    else:
        form = UserRegistrationForm()
    return render(request, 'expenses/register.html', {'form': form})

class CustomLoginView(LoginView):
    template_name = 'expenses/login.html'
    redirect_authenticated_user = True

@login_required
def dashboard(request):
    groups = request.user.expense_groups.all().order_by('-created_at')
    if request.method == 'POST':
        group_name = request.POST.get('group_name')
        member_names = request.POST.getlist('members')
        phone_numbers = request.POST.getlist('phones')
        payment_infos = request.POST.getlist('payments')
        
        if group_name:
            group = Group.objects.create(name=group_name)
            group.users.add(request.user)
            for i, name in enumerate(member_names):
                if name.strip():
                    phone = phone_numbers[i] if i < len(phone_numbers) else ''
                    payment = payment_infos[i] if i < len(payment_infos) else ''
                    Member.objects.create(
                        group=group, 
                        name=name.strip(),
                        phone_number=phone.strip(),
                        payment_info=payment.strip()
                    )
            return redirect('dashboard')
            
    return render(request, 'expenses/dashboard.html', {'groups': groups})

@login_required
def delete_group(request, group_id):
    group = get_object_or_404(Group, id=group_id, users=request.user)
    group.delete()
    return redirect('dashboard')

@login_required
def member_expenses(request, member_id):
    member = get_object_or_404(Member, id=member_id, group__users=request.user)
    if request.method == 'POST':
        title = request.POST.get('title')
        amount = request.POST.get('amount')
        if title and amount:
            Expense.objects.create(member=member, title=title, amount=amount)
            return redirect('member_expenses', member_id=member.id)
            
    expenses = member.expenses.all().order_by('-date')
    total_paid = sum(e.amount for e in expenses)
    return render(request, 'expenses/member_expenses.html', {
        'member': member,
        'expenses': expenses,
        'total_paid': total_paid
    })

@login_required
def remove_member(request, member_id):
    member = get_object_or_404(Member, id=member_id, group__users=request.user)
    group_id = member.group.id
    member.delete()
    return redirect('group_summary', group_id=group_id)

@login_required
def group_summary(request, group_id):
    group = get_object_or_404(Group, id=group_id, users=request.user)
    members = group.members.all()
    
    settlements, member_data = calculate_settlements(members)
    
    # Total Group Expense
    total_group_expense = sum(d['expenses'] for d in member_data.values())
    
    return render(request, 'expenses/group_summary.html', {
        'group': group,
        'member_data': member_data.values(),
        'settlements': settlements,
        'total_group_expense': total_group_expense
    })



@login_required
def submit_payment(request, settlement_id):
    settlement = get_object_or_404(Settlement, id=settlement_id, group__users=request.user)
    if request.method == 'POST':
        amount = request.POST.get('amount')
        transaction_id = request.POST.get('transaction_id')
        method = request.POST.get('method')
        
        if amount and transaction_id:
            PaymentTransaction.objects.create(
                settlement=settlement,
                paid_amount=amount,
                transaction_id=transaction_id,
                payment_method=method,
                status='pending'
            )
    return redirect('group_summary', group_id=settlement.group.id)

@login_required
def verify_payment(request, transaction_id):
    transaction = get_object_or_404(PaymentTransaction, id=transaction_id, settlement__group__users=request.user)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'confirm':
            transaction.status = 'confirmed'
            transaction.confirmed_by_receiver = True
            transaction.save()
            
            # Update settlement
            settlement = transaction.settlement
            # Trigger recalculation implicitly via next load or update explicitly here
            # For correctness, we explicitly deduct here to ensure state consistency immediately
            settlement.remaining_amount = max(0, settlement.remaining_amount - transaction.paid_amount)
            if settlement.remaining_amount == 0:
                settlement.status = 'paid'
            elif settlement.remaining_amount < settlement.total_amount:
                settlement.status = 'partial'
            settlement.save()
            
        elif action == 'reject':
            transaction.status = 'rejected'
            transaction.save()
            
    return redirect('group_summary', group_id=transaction.settlement.group.id)

@login_required
def add_member(request, group_id):
    group = get_object_or_404(Group, id=group_id, users=request.user)
    if request.method == 'POST':
        name = request.POST.get('name')
        phone = request.POST.get('phone')
        payment = request.POST.get('payment')
        
        if name:
            Member.objects.create(
                group=group,
                name=name.strip(),
                phone_number=phone.strip() if phone else '',
                payment_info=payment.strip() if payment else ''
            )
            messages.success(request, f"Member '{name}' added successfully.")
            
    return redirect('group_summary', group_id=group.id)

@login_required
def edit_expense(request, expense_id):
    expense = get_object_or_404(Expense, id=expense_id, member__group__users=request.user)
    if expense.member.group.is_settled:
        messages.error(request, "This group is settled. You cannot edit expenses.")
        return redirect('member_expenses', member_id=expense.member.id)
        
    if request.method == 'POST':
        form = ExpenseForm(request.POST, instance=expense)
        if form.is_valid():
            form.save()
            messages.success(request, 'Expense updated successfully.')
            return redirect('member_expenses', member_id=expense.member.id)
    else:
        form = ExpenseForm(instance=expense)
    return render(request, 'expenses/edit_expense.html', {'form': form, 'expense': expense})

@login_required
def delete_expense(request, expense_id):
    expense = get_object_or_404(Expense, id=expense_id, member__group__users=request.user)
    member_id = expense.member.id
    if expense.member.group.is_settled:
        messages.error(request, "This group is settled. You cannot delete expenses.")
        return redirect('member_expenses', member_id=member_id)
        
    if request.method == 'POST':
        expense.delete()
        messages.success(request, 'Expense deleted successfully.')
        return redirect('member_expenses', member_id=member_id)
    return redirect('member_expenses', member_id=member_id)

@login_required
def payment_history(request, group_id):
    group = get_object_or_404(Group, id=group_id, users=request.user)
    # Get all transactions for this group via settlements
    transactions = PaymentTransaction.objects.filter(
        settlement__group=group, 
        status='confirmed'
    ).order_by('-created_at')
    
    return render(request, 'expenses/payment_history.html', {
        'group': group,
        'transactions': transactions
    })

