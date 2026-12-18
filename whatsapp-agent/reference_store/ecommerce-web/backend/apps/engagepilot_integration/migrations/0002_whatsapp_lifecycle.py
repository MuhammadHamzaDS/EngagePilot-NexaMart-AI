from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone

class Migration(migrations.Migration):
    dependencies = [('engagepilot_integration','0001_whatsapp_checkout')]
    operations = [migrations.CreateModel(
        name='WhatsAppLifecycleEvent',
        fields=[('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
            ('kind',models.CharField(max_length=20)),('value',models.CharField(max_length=30)),
            ('created_at',models.DateTimeField(default=django.utils.timezone.now)),('queued_at',models.DateTimeField(blank=True,null=True)),
            ('order',models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to='orders.order')),
            ('link',models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to='engagepilot_integration.whatsappcustomerlink'))],
        options={'constraints':[models.UniqueConstraint(fields=['order','link','kind','value'],name='uq_wa_lifecycle_transition')]})]
