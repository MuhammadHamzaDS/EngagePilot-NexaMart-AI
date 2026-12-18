from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [("engagepilot_integration", "0002_whatsapp_lifecycle")]

    operations = [
        migrations.CreateModel(
            name="WhatsAppEmailChallenge",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("phone_number_id", models.CharField(max_length=64)),
                ("wa_id", models.CharField(max_length=32)),
                ("mode", models.CharField(choices=[("REGISTER", "Register a new customer"), ("LINK", "Link an existing customer")], max_length=10)),
                ("full_name", models.CharField(blank=True, max_length=150)),
                ("email", models.EmailField(max_length=254)),
                ("otp_digest", models.CharField(max_length=64)),
                ("expires_at", models.DateTimeField()),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("setup_digest", models.CharField(blank=True, max_length=64)),
                ("setup_expires_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={"indexes": [models.Index(fields=["email", "created_at"], name="ep_wa_email_created_idx")]},
        ),
        migrations.AddConstraint(model_name="whatsappemailchallenge", constraint=models.UniqueConstraint(fields=("phone_number_id", "wa_id"), name="uq_ep_wa_signup_sender")),
    ]
