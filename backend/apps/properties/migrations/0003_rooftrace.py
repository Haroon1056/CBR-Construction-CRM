from django.db import migrations, models
import django.db.models.deletion
import apps.leads.attachments_models

class Migration(migrations.Migration):
    dependencies = [('properties', '0002_roofmeasurement'), ('customers','0003_customerpropertyphoto'), ('accounts','0001_initial')]
    operations = [
        migrations.CreateModel(
            name='RoofTrace',
            fields=[
                ('property', models.OneToOneField(primary_key=True, serialize=False, related_name='roof_trace', on_delete=django.db.models.deletion.CASCADE, to='customers.customerproperty')),
                ('image', models.ImageField(blank=True, upload_to='roof_traces/%Y/%m/', storage=apps.leads.attachments_models.PrivateLeadStorage())),
                ('points', models.JSONField(default=list, blank=True)),
                ('scale_points', models.JSONField(default=list, blank=True)),
                ('known_distance_ft', models.DecimalField(max_digits=9,decimal_places=2,null=True,blank=True)),
                ('overhead_confirmed', models.BooleanField(default=False)),
                ('method', models.CharField(max_length=15,choices=[('manual','Manual'),('experimental','Experimental suggestion')], default='manual')),
                ('review_state', models.CharField(max_length=12,choices=[('draft','Draft'),('reviewed','Reviewed')],default='draft')),
                ('updated_at',models.DateTimeField(auto_now=True)),
                ('updated_by',models.ForeignKey(to='accounts.user',on_delete=django.db.models.deletion.PROTECT)),
            ],
        ),
    ]
