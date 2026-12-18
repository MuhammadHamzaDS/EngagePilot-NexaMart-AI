from django.conf import settings
from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from django.utils import timezone
from apps.orders.models import Order
from .models import WhatsAppCustomerLink, WhatsAppLifecycleEvent

@receiver(pre_save,sender=Order,dispatch_uid='nexamart_lifecycle_before')
def previous_order_state(sender,instance,raw=False,**kwargs):
    if raw or not getattr(settings,'NEXAMART_WHATSAPP_LIFECYCLE_ENABLED',False):return
    instance._wa_previous=Order.objects.filter(pk=instance.pk).values('status','payment_status').first() if instance.pk else None

@receiver(post_save,sender=Order,dispatch_uid='nexamart_lifecycle_after')
def capture(sender,instance,created,raw=False,update_fields=None,**kwargs):
    if raw or not getattr(settings,'NEXAMART_WHATSAPP_LIFECYCLE_ENABLED',False):return
    old=getattr(instance,'_wa_previous',None) or {}
    transitions=[]
    if created:transitions.append(('created','PLACED'))
    else:
        for field,kind in [('status','status'),('payment_status','payment')]:
            if (update_fields is None or field in update_fields) and field in old and old[field]!=getattr(instance,field):transitions.append((kind,getattr(instance,field)))
    if not transitions:return
    phone=str(getattr(settings,'NEXAMART_WHATSAPP_PHONE_ID',''))
    links=WhatsAppCustomerLink.objects.filter(customer_id=instance.customer_id,phone_number_id=phone,notifications_opt_in=True)
    # Called inside existing atomic order services, so rollback also rolls back the event.
    for link in links:
        for kind,value in transitions:
            WhatsAppLifecycleEvent.objects.get_or_create(order=instance,link=link,kind=kind,value=value)
