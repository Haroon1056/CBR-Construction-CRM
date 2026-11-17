from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    initial = True
    dependencies = [('customers', '0003_customerpropertyphoto')]
    operations = [migrations.CreateModel(name='RoofAsset', fields=[
        ('property', models.OneToOneField(to='customers.customerproperty', on_delete=django.db.models.deletion.CASCADE, related_name='roof_asset', primary_key=True, serialize=False)),
        ('roof_brand', models.CharField(max_length=120, blank=True, default='')),
        ('roof_material', models.CharField(max_length=120, blank=True, default='')),
        ('installation_year', models.PositiveSmallIntegerField(null=True, blank=True)),
        ('condition', models.CharField(max_length=20, blank=True, default='', choices=[('good','Good'),('fair','Fair'),('poor','Poor'),('unknown','Unknown')])),
        ('warranty_expiry_year', models.PositiveSmallIntegerField(null=True, blank=True)),
        ('roof_color', models.CharField(max_length=80, blank=True, default='')),
        ('ventilation', models.CharField(max_length=120, blank=True, default='')),
        ('gutters', models.CharField(max_length=120, blank=True, default='')),
        ('skylights', models.PositiveSmallIntegerField(null=True, blank=True)),
        ('stories', models.PositiveSmallIntegerField(null=True, blank=True)),
        ('pitch_description', models.CharField(max_length=80, blank=True, default='')),
        ('notes', models.TextField(blank=True, default='')),
        ('updated_at', models.DateTimeField(auto_now=True)),
    ])]
