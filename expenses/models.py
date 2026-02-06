from django.db import models
from django.contrib.auth.models import User

class Group(models.Model):
    name = models.CharField(max_length=100)
    users = models.ManyToManyField(User, related_name='expense_groups')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


    @property
    def is_settled(self):
        """
        A group is considered settled if it has at least one settlement record
        and all settlement records are marked as 'paid'.
        """
        settlements = self.settlements.all()
        return settlements.exists() and not settlements.exclude(status='paid').exists()

class Member(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='members')
    name = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    payment_info = models.CharField(max_length=100, blank=True, null=True, help_text="e.g., UPI ID or payment link")

    def __str__(self):
        return f"{self.name} ({self.group.name})"

class Expense(models.Model):
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='expenses')
    title = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title}: {self.amount}"

class Settlement(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('partial', 'Partial'),
        ('paid', 'Paid'),
    ]
    
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='settlements')
    payer = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='settlements_to_pay')
    payee = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='settlements_to_receive')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    remaining_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    last_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.payer.name} -> {self.payee.name}: {self.remaining_amount}/{self.total_amount}"

class PaymentTransaction(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Confirmation'),
        ('confirmed', 'Confirmed'),
        ('rejected', 'Rejected'),
    ]
    
    settlement = models.ForeignKey(Settlement, on_delete=models.CASCADE, related_name='transactions')
    transaction_id = models.CharField(max_length=100)
    payment_method = models.CharField(max_length=50)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2)
    confirmed_by_receiver = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.transaction_id} ({self.paid_amount})"
