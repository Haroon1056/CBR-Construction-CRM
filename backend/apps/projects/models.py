"""Module 10: organization-scoped roofing project operations."""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from apps.leads.attachments_models import PrivateLeadStorage

private_project_storage = PrivateLeadStorage()

class Project(models.Model):
    STATUSES = [('scheduled','Scheduled'),('in_progress','In Progress'),('on_hold','On Hold'),('completed','Completed'),('cancelled','Cancelled')]
    TYPES = [('replacement','Roof Replacement'),('repair','Roof Repair'),('installation','New Roof Installation'),('inspection','Roof Inspection'),('gutters','Gutter Installation'),('other','Other')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey('accounts.Organization', on_delete=models.PROTECT, related_name='projects')
    contract = models.OneToOneField('contracts.Contract', on_delete=models.PROTECT, null=True, blank=True, related_name='project')
    customer = models.ForeignKey('customers.Customer', on_delete=models.PROTECT, related_name='projects')
    property = models.ForeignKey('customers.CustomerProperty', on_delete=models.PROTECT, related_name='projects')
    assigned_to = models.ForeignKey('accounts.Membership', null=True, blank=True, on_delete=models.SET_NULL, related_name='managed_projects')
    crew = models.ManyToManyField('accounts.Membership', blank=True, related_name='crew_projects')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_projects')
    title = models.CharField(max_length=180)
    project_type = models.CharField(max_length=24, choices=TYPES, default='replacement')
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUSES, default='scheduled')
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0'))
    customer_name_snapshot = models.CharField(max_length=220, blank=True)
    property_address_snapshot = models.CharField(max_length=500, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ('-created_at','-id')
        indexes = [models.Index(fields=['organization','status']),models.Index(fields=['organization','start_date'])]

class ProjectTask(models.Model):
    STATUSES = [('pending','Pending'),('in_progress','In Progress'),('completed','Completed')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=200)
    status = models.CharField(max_length=20, choices=STATUSES, default='pending')
    assigned_to = models.ForeignKey('accounts.Membership', null=True, blank=True, on_delete=models.SET_NULL)
    due_date = models.DateField(null=True, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ('sort_order','created_at')

class ProjectExpense(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='expenses')
    category = models.CharField(max_length=60)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    expense_date = models.DateField()
    notes = models.CharField(max_length=300, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ('-expense_date','-created_at')

class ProjectMaterial(models.Model):
    STATUSES = [('planned','Planned'),('ordered','Ordered'),('delivered','Delivered'),('cancelled','Cancelled')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='materials')
    name = models.CharField(max_length=200)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit = models.CharField(max_length=40, default='each')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    status = models.CharField(max_length=20, choices=STATUSES, default='planned')
    notes = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ('created_at',)

class ProjectPhoto(models.Model):
    STAGES = [('before','Before'),('during','During'),('after','After')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='photos')
    photo = models.ImageField(storage=private_project_storage, upload_to='projects/%Y/%m/')
    stage = models.CharField(max_length=10, choices=STAGES, default='during')
    caption = models.CharField(max_length=220, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ('-created_at',)

class ProjectDocument(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='documents')
    file = models.FileField(storage=private_project_storage, upload_to='project_documents/%Y/%m/')
    filename = models.CharField(max_length=180)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ('-created_at',)

class ProjectUpdate(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='updates')
    message = models.TextField(max_length=3000)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ('-created_at',)

class ProjectEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=50)
    detail = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ('-created_at',)
