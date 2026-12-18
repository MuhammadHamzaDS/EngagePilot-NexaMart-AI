"""Tests for WhatsApp listing the same catalog that public NexaMart displays."""
import json
import httpx
import pytest
from app.config import Config
from app.engine import Engine
from app.router import route
from app.store import Store, StoreError

SENDER = '923001234567'
CID = 'customer:1'

def config(tmp_path):
    return Config('http://127.0.0.1:8001','secret','9b6e6cb3-f43c-4c38-8897-f0715c6e3143',
                  'http://127.0.0.1:5173/account','secret','verify','test-token','12345678901','v26.0',str(tmp_path/'x.db'))

def products(n=25):
    return [dict(id=101+i, name=f'Product {i+1:02d}', sku=f'SKU-{i+1:02d}',
                 final_price=f'{100+i}.00', price=f'{100+i}.00', in_stock=True,
                 description=f'Details for {i+1}',
                 images=[{'image':f'http://127.0.0.1:8001/media/products/{101+i}/photo.jpg','is_primary':True}])
            for i in range(n)]

class Backend:
    def __init__(self,n=25,paginated=False):
        self.products=products(n)
        self.paginated=paginated
        self.added=[]
        self.catalog_reads=0
    def handle(self,request):
        path=request.url.path
        if request.method=='GET' and path=='/api/catalog/products/':
            self.catalog_reads+=1
            if self.paginated:
                page=int(request.url.params.get('page','1'))
                start=(page-1)*10
                return httpx.Response(200,json={'count':len(self.products),'results':self.products[start:start+10],
                        'next':f'/api/catalog/products/?page={page+1}' if start+10<len(self.products) else None})
            return httpx.Response(200,json=self.products)
        if path.endswith('/whatsapp/identity/'):
            return httpx.Response(200,json={'linked':True,'verified_customer_id':CID})
        if path.endswith('/capabilities/products/search/'):
            data=json.loads(request.content)
            sku=data['query']
            p=next((p for p in self.products if p['sku']==sku),None)
            if not p:return httpx.Response(200,json={'products':[]})
            return httpx.Response(200,json={'products':[dict(id=f"product:{p['id']}", title=p['name'],
                description=p['description'], available=True,
                price={'minimum':p['final_price'],'maximum':p['final_price']},
                image={'url':f"/media/products/{p['id']}/photo.jpg"},variants=[])]})
        if path.endswith('/capabilities/cart/add-item/'):
            data=json.loads(request.content);self.added.append(data)
            return httpx.Response(200,json={'cart':{'lines':[{'product_title':'Selected product','variant_title':None,
                'quantity':data['quantity'],'line_total':'100.00'}], 'subtotal_amount':'100.00'}})
        raise AssertionError((request.method,path,request.content))

@pytest.fixture
def agent(tmp_path):
    c=config(tmp_path);b=Backend();s=Store(c,httpx.MockTransport(b.handle));e=Engine(s,c);state={}
    yield b,e,state,s
    s.close()

@pytest.mark.parametrize('text,intent',[
    ('show products','catalog'),('SHOW ALL PRODUCTS','catalog'),('products show kro','catalog'),
    ('products dikhao','catalog'),('saare products dikhao','catalog'),('all items','catalog'),
    ('next','catalog_next'),('more products','catalog_next'),('previous','catalog_prev'),
    ('page 3','catalog_page'),('show cart','cart'),('search headphones','search'),
])
def test_phrases(text,intent):
    assert route(text)[0]==intent

def test_list_all_and_navigate_by_page(agent):
    b,e,state,s=agent
    answer=e.reply(SENDER,'show all products',state)
    assert '25 total' in answer and 'page 1/4' in answer
    assert 'Product 01' in answer and 'Product 09' not in answer
    assert len(state['catalog'])==25
    answer=e.reply(SENDER,'next',state)
    assert 'page 2/4' in answer and 'Product 09' in answer and 'Product 17' not in answer
    answer=e.reply(SENDER,'page 4',state)
    assert 'page 4/4' in answer and 'Product 25' in answer
    assert 'Page not available' in e.reply(SENDER,'next',state)
    assert state['catalog_page']==3
    assert 'page 3/4' in e.reply(SENDER,'previous',state)
    assert b.catalog_reads==1  # Page navigation does not fetch new catalog unnecessarily.

def test_details_photo_and_add_current_page_product(agent):
    b,e,state,s=agent
    e.reply(SENDER,'products',state)
    e.reply(SENDER,'page 3',state)
    result=e.reply(SENDER,'details 1',state)
    assert 'Product 17' in result
    assert 'PKR 116.00' in result
    assert '/media/products/117/photo.jpg' in result
    result=e.reply(SENDER,'add 1',state)
    assert 'Added Product 17' in result
    assert b.added[0]['product_id']=='product:117'
    assert b.added[0]['verified_customer_id']==CID
    assert b.added[0]['quantity']==1

def test_no_catalog_next_without_loading(agent):
    b,e,state,s=agent
    assert 'SHOW PRODUCTS first' in e.reply(SENDER,'next',state)

def test_public_catalog_pagination(tmp_path):
    c=config(tmp_path);b=Backend(27,paginated=True);s=Store(c,httpx.MockTransport(b.handle))
    try:
        result=s.catalog()
        assert len(result)==27
        assert b.catalog_reads==3
    finally:s.close()

def test_reject_external_redirect_and_catalog_link(tmp_path):
    c=config(tmp_path)
    def mock(request):
        return httpx.Response(200,json={'results':products(1),'next':'https://evil.example.com/steal'})
    s=Store(c,httpx.MockTransport(mock))
    try:
        with pytest.raises(StoreError):s.catalog()
    finally:s.close()

def test_reject_catalog_http_errors(tmp_path):
    c=config(tmp_path)
    s=Store(c,httpx.MockTransport(lambda request:httpx.Response(503)))
    try:
        with pytest.raises(StoreError) as exc:s.catalog()
        assert exc.value.status==503
    finally:s.close()

def test_unknown_images_are_not_forwarded(tmp_path):
    c=config(tmp_path);b=Backend(1);b.products[0]['images']=[{'image':'https://evil.example.org/media/products/1/photo.jpg','is_primary':True}]
    s=Store(c,httpx.MockTransport(b.handle));e=Engine(s,c)
    state={}
    try:
        e.reply(SENDER,'products',state)
        assert not state['products'][0]['image']
    finally:s.close()
