from datetime import timedelta
from django.conf import settings
from django.db.models import F
from django.utils import timezone
from rest_framework.response import Response
from .views import EngagePilotAPIView
from .whatsapp_views import valid_phone_id
from .models import WhatsAppLifecycleEvent

class LifecycleBase(EngagePilotAPIView):
    def scoped(self,request):
        phone=str(request.data.get('phone_number_id',''))
        if not getattr(settings,'NEXAMART_WHATSAPP_LIFECYCLE_ENABLED',False) or not valid_phone_id(request) or not phone or phone!=str(getattr(settings,'NEXAMART_WHATSAPP_PHONE_ID','')):return None
        return WhatsAppLifecycleEvent.objects.filter(link__phone_number_id=phone,link__notifications_opt_in=True,link__customer__is_active=True,link__customer_id=F('order__customer_id'),created_at__gte=timezone.now()-timedelta(days=7))
    @staticmethod
    def get_event(q,request):
        i=str(request.data.get('event_id',''))
        return q.select_related('order','link').filter(pk=int(i)).first() if i.isdecimal() and len(i)<=18 else None

class LifecyclePending(LifecycleBase):
    def post(self,request):
        q=self.scoped(request)
        if q is None:return Response({'detail':'Lifecycle unavailable.'},status=403)
        return Response({'events':list(q.filter(queued_at__isnull=True).order_by('created_at','pk').values_list('pk',flat=True)[:100])})

class LifecycleEvent(LifecycleBase):
    def post(self,request):
        q=self.scoped(request)
        if q is None:return Response({'detail':'Lifecycle unavailable.'},status=403)
        e=self.get_event(q,request)
        if not e:return Response({'eligible':False},status=404)
        # Do not send stale status/payment messages after another transition.
        if (e.kind=='status' and e.order.status!=e.value) or (e.kind=='payment' and e.order.payment_status!=e.value) or (e.kind=='created' and e.order.status=='CANCELLED'):
            return Response({'eligible':False})
        update={'created':'Order received','status':'Order status: '+e.value.replace('_',' ').title(),'payment':'Payment status: '+e.value.replace('_',' ').title()}[e.kind]
        return Response({'eligible':True,'to':e.link.wa_id,'order_number':e.order.order_number,'update':update})

class LifecycleAck(LifecycleBase):
    def post(self,request):
        q=self.scoped(request)
        if q is None:return Response({'detail':'Lifecycle unavailable.'},status=403)
        e=self.get_event(q,request)
        if e:q.filter(pk=e.pk,queued_at__isnull=True).update(queued_at=timezone.now())
        return Response({'accepted':True})
