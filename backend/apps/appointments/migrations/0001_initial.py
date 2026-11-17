import uuid
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    initial=True
    dependencies=[migrations.swappable_dependency(settings.AUTH_USER_MODEL),('accounts','0001_initial'),('leads','0001_initial'),('customers','0001_initial')]
    operations=[
      migrations.CreateModel(name='Appointment',fields=[
        ('id',models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
        ('kind',models.CharField(max_length=30,default='roof_inspection',choices=[('roof_inspection','Roof Inspection'),('estimate_meeting','Estimate Meeting'),('client_meeting','Client Meeting'),('installation','Installation'),('follow_up','Follow Up'),('other','Other')])),
        ('title',models.CharField(max_length=160,blank=True,default='')),('starts_at',models.DateTimeField()),('ends_at',models.DateTimeField()),('timezone',models.CharField(max_length=64,default='UTC')),
        ('status',models.CharField(max_length=20,default='scheduled',choices=[('scheduled','Scheduled'),('confirmed','Confirmed'),('completed','Completed'),('cancelled','Cancelled'),('no_show','No Show')])),
        ('location_note',models.CharField(max_length=255,blank=True,default='')),('notes',models.TextField(max_length=3000,blank=True,default='')),('tags',models.JSONField(default=list,blank=True)),
        ('created_at',models.DateTimeField(auto_now_add=True)),('updated_at',models.DateTimeField(auto_now=True)),
        ('organization',models.ForeignKey(to='accounts.organization',on_delete=django.db.models.deletion.PROTECT,related_name='appointments')),
        ('lead',models.ForeignKey(to='leads.lead',null=True,blank=True,on_delete=django.db.models.deletion.PROTECT,related_name='appointments')),
        ('customer',models.ForeignKey(to='customers.customer',null=True,blank=True,on_delete=django.db.models.deletion.PROTECT,related_name='appointments')),
        ('property',models.ForeignKey(to='customers.customerproperty',null=True,blank=True,on_delete=django.db.models.deletion.PROTECT,related_name='appointments')),
        ('created_by',models.ForeignKey(to=settings.AUTH_USER_MODEL,on_delete=django.db.models.deletion.PROTECT,related_name='created_appointments')),
        ('updated_by',models.ForeignKey(to=settings.AUTH_USER_MODEL,on_delete=django.db.models.deletion.PROTECT,related_name='updated_appointments')),
        ('assignees',models.ManyToManyField(to='accounts.membership',related_name='appointments',blank=True)),
      ],options={'ordering':['starts_at','id']}),
      migrations.CreateModel(name='AppointmentEvent',fields=[
        ('id',models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),('action',models.CharField(max_length=48)),('detail',models.CharField(max_length=300,blank=True,default='')),('at',models.DateTimeField(auto_now_add=True)),
        ('appointment',models.ForeignKey(to='appointments.appointment',on_delete=django.db.models.deletion.CASCADE,related_name='events')),
        ('actor',models.ForeignKey(to=settings.AUTH_USER_MODEL,on_delete=django.db.models.deletion.PROTECT)),
      ],options={'ordering':['-at','-id']}),
      migrations.AddIndex(model_name='appointment',index=models.Index(fields=['organization','starts_at'],name='apt_org_start_idx')),
      migrations.AddIndex(model_name='appointment',index=models.Index(fields=['organization','status'],name='apt_org_status_idx')),
      migrations.AddConstraint(model_name='appointment',constraint=models.CheckConstraint(condition=models.Q(ends_at__gt=models.F('starts_at')),name='apt_end_after_start')),
    ]
