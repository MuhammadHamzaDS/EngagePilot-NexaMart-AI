import httpx
from urllib.parse import urljoin, urlsplit

class StoreError(Exception):
    def __init__(self, status=0):
        self.status=status
        super().__init__(f'NexaMart request failed ({status})')

class Store:
    def __init__(self, config, transport=None):
        self.client=httpx.Client(base_url=config.store_url+'/api/integrations/engagepilot/',headers={'Authorization':'Bearer '+config.store_token,'X-EngagePilot-Connection-ID':config.connection},timeout=15,transport=transport)
        self.phone_id=config.phone_id
        self.public_client=httpx.Client(base_url=config.store_url,timeout=15,transport=transport)
    def close(self): self.client.close(); self.public_client.close()
    def call(self,path,data=None,method='POST'):
        try:
            r=self.client.request(method,path,json=data)
            if not r.is_success: raise StoreError(r.status_code)
            return r.json()
        except (httpx.HTTPError,ValueError) as e: raise StoreError() from e
    def public_settings(self):
        try:
            r=self.public_client.get("/api/store-settings/")
            if not r.is_success:raise StoreError(r.status_code)
            return r.json()
        except (httpx.HTTPError,ValueError) as e:raise StoreError() from e
    def identity(self,sender):
        d=self.call('whatsapp/identity/',{'phone_number_id':self.phone_id,'wa_id':sender})
        return d['verified_customer_id'] if d.get('linked') else None
    def bind(self,sender,code):
        return self.call('whatsapp/bind/',{'phone_number_id':self.phone_id,'wa_id':sender,'code':code}).get('linked',False)
    def products(self,q,**filters): return self.call('capabilities/products/search/',{'query':q,'limit':8,'available_only':False,**filters})['products']
    def catalog(self):
        """Read the same PUBLIC catalog that the NexaMart storefront displays.

        Avoid the 8-result private search limit. Accept both unpaginated DRF
        arrays and paginated DRF responses. Follow only same-origin catalog
        pages, not arbitrary links returned by an upstream server.
        """
        path='/api/catalog/products/'
        url=path
        seen=set()
        rows=[]
        for _ in range(200):
            # Guard against SSRF, cross-origin redirects and pagination loops.
            resolved=urljoin(str(self.public_client.base_url), url)
            origin=urlsplit(str(self.public_client.base_url))
            target=urlsplit(resolved)
            if (target.scheme,target.netloc,target.path)!=(origin.scheme,origin.netloc,path) or resolved in seen:
                raise StoreError(502)
            seen.add(resolved)
            try:
                response=self.public_client.get(resolved,follow_redirects=False)
                if not response.is_success: raise StoreError(response.status_code)
                data=response.json()
            except (httpx.HTTPError,ValueError) as e:
                raise StoreError() from e
            if isinstance(data,list):
                page=data; url=None
            elif isinstance(data,dict) and isinstance(data.get('results'),list):
                page=data['results'];url=data.get('next')
            else:
                raise StoreError(502)
            rows.extend(page)
            if len(rows)>5000:
                raise StoreError(507)  # Refuse to present a partial catalog as complete.
            if not url:
                return rows
        raise StoreError(507)

    def inventory(self,item,qty=1): return self.call('capabilities/inventory/check/',{'item_id':item,'requested_quantity':qty})
    def cart(self,cid): return self.call('capabilities/cart/get/',{'verified_customer_id':cid})['cart']
    def cart_op(self,cid,op,**args): return self.call('capabilities/cart/'+op+'/',{'verified_customer_id':cid,**args})
    def orders(self,cid): return self.call('capabilities/orders/list/',{'verified_customer_id':cid,'include_cancelled':True})['orders']
    def resolve(self,cid,ref): return self.call('capabilities/orders/resolve/',{'verified_customer_id':cid,'order_reference':ref,'allow_cancelled':True})
    def cancel(self,cid,oid): return self.call('capabilities/orders/cancel/',{'verified_customer_id':cid,'order_id':oid,'ownership_verified':True})
    def action(self,cid,action,**args): return self.call('capabilities/customer/action/',{'verified_customer_id':cid,'action':action,'arguments':args})

    def lifecycle_pending(self):return self.call('whatsapp/lifecycle/pending/',{'phone_number_id':self.phone_id})['events']
    def lifecycle_event(self,i):return self.call('whatsapp/lifecycle/event/',{'phone_number_id':self.phone_id,'event_id':i})

    # NEXAMART_TICKET_NOTICE_CONNECTOR
    def ticket_notice_pending(self):
        return self.call(
            "whatsapp/ticket-notify/pending/",
            {"phone_number_id": self.phone_id},
        )["events"]

    def ticket_notice_event(self, event_id):
        return self.call(
            "whatsapp/ticket-notify/event/",
            {
                "phone_number_id": self.phone_id,
                "event_id": event_id,
            },
        )


    # NEXAMART_TICKET_DELIVERY_RESULT_CONNECTOR
    def ticket_notice_result(
        self,
        event_id,
        outcome,
        provider_message_id="",
        error_code="",
    ):
        """Report WhatsApp API outcome to NexaMart Django."""
        return self.call(
            "whatsapp/ticket-notify/result/",
            {
                "phone_number_id": self.phone_id,
                "event_id": str(event_id),
                "outcome": str(outcome),
                "provider_message_id": str(
                    provider_message_id or ""
                ),
                "error_code": str(error_code or ""),
            },
        )

    def ticket_notice_ack(self, event_id):
        return self.call(
            "whatsapp/ticket-notify/ack/",
            {
                "phone_number_id": self.phone_id,
                "event_id": event_id,
            },
        )

    def lifecycle_ack(self,i):return self.call('whatsapp/lifecycle/ack/',{'phone_number_id':self.phone_id,'event_id':i})

    # V3: Django owns identity, OTP verification, password setup and user creation.
    # Only authenticated, signed Meta-sender messages may reach these service calls.
    def signup_start(self, sender, email, full_name='', mode='REGISTER'):
        return self.call('whatsapp/signup/start/', {
            'phone_number_id': self.phone_id, 'wa_id': sender,
            'email': email, 'full_name': full_name, 'mode': mode,
        })

    def signup_verify(self, sender, code):
        return self.call('whatsapp/signup/verify/', {
            'phone_number_id': self.phone_id, 'wa_id': sender, 'code': code,
        })
