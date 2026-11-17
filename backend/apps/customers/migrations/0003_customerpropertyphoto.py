import uuid
import apps.leads.attachments_models
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('customers', '0002_customer_source_customerproperty_photo'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [migrations.CreateModel(
        name='CustomerPropertyPhoto',
        fields=[
            ('id', models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ('image', models.ImageField(upload_to='customer_property_gallery/%Y/%m/', storage=apps.leads.attachments_models.PrivateLeadStorage())),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('property', models.ForeignKey(to='customers.customerproperty', on_delete=django.db.models.deletion.CASCADE, related_name='gallery_photos')),
            ('uploaded_by', models.ForeignKey(to=settings.AUTH_USER_MODEL, on_delete=django.db.models.deletion.PROTECT)),
        ],
        options={'ordering':['-created_at','-id']},
    )]
