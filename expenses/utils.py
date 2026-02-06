from decimal import Decimal
from django.db.models import Sum

def calculate_settlements(members):
    """
    Calculates who pays whom based on members' expenses and confirmed payments.
    """
    from .models import Settlement, PaymentTransaction
    
    total_expense = Decimal('0.00')
    member_data = {}

    # 1. Calculate Raw Expenses
    for member in members:
        expenses_total = sum(expense.amount for expense in member.expenses.all())
        member_data[member.id] = {
            'member': member,
            'expenses': expenses_total,
            'net_paid': expenses_total,
            'balance': Decimal('0.00'),
            'status': 'Settled'
        }
        total_expense += expenses_total

    num_members = len(members)
    if num_members == 0:
        return [], member_data

    # Use precise division, do not quantize yet
    equal_share = total_expense / num_members

    # 2. Add Confirmed Payments to determine current financial standing
    for m_id, data in member_data.items():
        member = data['member']
        sent = PaymentTransaction.objects.filter(settlement__payer=member, status='confirmed').aggregate(Sum('paid_amount'))['paid_amount__sum'] or Decimal('0.00')
        received = PaymentTransaction.objects.filter(settlement__payee=member, status='confirmed').aggregate(Sum('paid_amount'))['paid_amount__sum'] or Decimal('0.00')
        
        data['net_paid'] = data['expenses'] + sent - received
        data['share'] = equal_share

    # 3. Calculate Net Balance and define Status
    debtors = []
    creditors = []

    for m_id, data in member_data.items():
        net_balance = data['net_paid'] - equal_share
        data['balance'] = net_balance
        
        # Use a small epsilon (0.005) to handle floating point residuals
        if net_balance > 0.005:
            data['status'] = f"Gets ₹{net_balance:.2f}"
            data['color'] = 'text-green-600'
            creditors.append({'id': m_id, 'amount': net_balance})
        elif net_balance < -0.005:
            data['status'] = f"Pays ₹{abs(net_balance):.2f}"
            data['color'] = 'text-red-600'
            debtors.append({'id': m_id, 'amount': abs(net_balance)})
        else:
            data['status'] = "Settled"
            data['color'] = 'text-gray-500'

    # 4. Settlement Algorithm (Greedy)
    calculated_settlements = []
    debtors.sort(key=lambda x: x['amount'], reverse=True)
    creditors.sort(key=lambda x: x['amount'], reverse=True)

    d_idx, c_idx = 0, 0
    while d_idx < len(debtors) and c_idx < len(creditors):
        debtor, creditor = debtors[d_idx], creditors[c_idx]
        amount = min(debtor['amount'], creditor['amount'])
        
        if amount > 0.005:
            calculated_settlements.append({
                'payer_id': debtor['id'],
                'payee_id': creditor['id'],
                'amount': amount.quantize(Decimal('0.01'))
            })

        debtor['amount'] -= amount
        creditor['amount'] -= amount
        if debtor['amount'] < 0.005: d_idx += 1
        if creditor['amount'] < 0.005: c_idx += 1
            
    # 5. Sync with Database
    final_settlements = []
    group = members[0].group
    active_settlements_ids = []

    for item in calculated_settlements:
        payer = member_data[item['payer_id']]['member']
        payee = member_data[item['payee_id']]['member']
        
        # The amount from greedy is the REMAINING balance to be paid
        remaining = item['amount']
        
        # To show a consistent "Total Debt", we add back confirmed payments for this pair
        confirmed_for_pair = PaymentTransaction.objects.filter(
            settlement__payer=payer, 
            settlement__payee=payee, 
            status='confirmed'
        ).aggregate(Sum('paid_amount'))['paid_amount__sum'] or Decimal('0.00')
        
        total_historical = remaining + confirmed_for_pair
        
        settlement, created = Settlement.objects.update_or_create(
            group=group, payer=payer, payee=payee,
            defaults={
                'total_amount': total_historical,
                'remaining_amount': remaining,
                'status': 'partial' if confirmed_for_pair > 0 else 'pending'
            }
        )
        if remaining == 0:
            settlement.status = 'paid'
            settlement.save()
            
        active_settlements_ids.append(settlement.id)
        final_settlements.append(settlement)
        
    # Mark others as paid/0
    Settlement.objects.filter(group=group).exclude(id__in=active_settlements_ids).update(
        remaining_amount=0, 
        status='paid'
    )
            
    return final_settlements, member_data
