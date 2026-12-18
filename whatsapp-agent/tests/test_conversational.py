"""Conversational regressions: no user-facing rigid command lists as fallback."""
import pytest
from app.router import route
from test_agent import Backend, config, SENDER, CID
from app.store import Store
from app.engine import Engine
import httpx

@pytest.mark.parametrize('utterance,intent', [
    ('Hi', 'greeting'), ('Hi!', 'greeting'), ('aoa', 'greeting'),
    ('Assalamualaikum', 'greeting'), ('help', 'help'), ('menu', 'help'),
    ('detail', 'details'), ('details', 'details'), ('details 1', 'details'),
    ('detail 1', 'details'), ('product detail 1', 'details'),
    ('iski detail', 'details'), ('iski details', 'details'),
    ('price kya hai', 'price'), ('iske bare mein batao', 'details'),
    ('stock', 'stock'), ('show all products', 'catalog'),
    ('mere orders dikhao', 'orders'), ('track ORD-TEST55', 'track'),
    ('add it', 'add'), ('add kar do', 'add'),
])
def test_aliases(utterance, intent):
    assert route(utterance)[0] == intent

def test_greeting_help_and_unknown(tmp_path):
    c=config(tmp_path);backend=Backend();store=Store(c,httpx.MockTransport(backend.handle));engine=Engine(store,c)
    try:
        state={}
        greeting=engine.reply(SENDER,'Hi',state)
        assert 'NexaMart' in greeting and 'khush aamdeed' in greeting
        assert 'search headphones |' not in greeting
        assert 'Shopping:' in engine.reply(SENDER,'help',state)
        response=engine.reply(SENDER,'aksdjf random thing',state)
        assert 'I did not understand' not in response
        assert 'Mera order kahan hai' in response
    finally:store.close()

def test_detail_with_no_context_asks_which(tmp_path):
    c=config(tmp_path);backend=Backend();store=Store(c,httpx.MockTransport(backend.handle));engine=Engine(store,c)
    try:
        assert 'Kis product' in engine.reply(SENDER,'Detail',{})
    finally:store.close()

def test_detail_info_stock_followup_from_search(tmp_path):
    c=config(tmp_path);backend=Backend();store=Store(c,httpx.MockTransport(backend.handle));engine=Engine(store,c)
    try:
        state={}
        assert 'JBL' in engine.reply(SENDER,'search JBL',state)
        assert 'Wireless' in engine.reply(SENDER,'detail',state)
        assert 'JBL' in engine.reply(SENDER,'iski details',state)
        assert 'Stock quantity' in engine.reply(SENDER,'stock',state)
    finally:store.close()

def test_details_keep_original_numbered_results(tmp_path):
    c=config(tmp_path);backend=Backend();store=Store(c,httpx.MockTransport(backend.handle));engine=Engine(store,c)
    try:
        state={'cid':CID,'products':[
            {'id':'product:101','title':'Product One','price':'100','available':True,'description':'one'},
            {'id':'product:102','title':'Product Two','price':'200','available':True,'description':'two'}]}
        assert 'Product One' in engine.reply(SENDER,'detail 1',state)
        assert len(state['products'])==2
        assert 'Product Two' in engine.reply(SENDER,'details 2',state)
        assert len(state['products'])==2
    finally:store.close()

def test_unlinked_add_safely_requires_account(tmp_path):
    c=config(tmp_path);backend=Backend();backend.linked.pop(SENDER)
    store=Store(c,httpx.MockTransport(backend.handle));engine=Engine(store,c)
    try:
        assert 'SIGNUP' in engine.reply(SENDER,'add it',{})
        assert not any('/cart/' in path for path,_ in backend.requests)
    finally:store.close()
