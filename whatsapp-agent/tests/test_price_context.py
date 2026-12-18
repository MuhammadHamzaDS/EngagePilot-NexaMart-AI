import pytest
from app.router import route
from test_full_catalog import SENDER, agent
from test_agent import Backend, config
from app.store import Store
from app.engine import Engine
import httpx

@pytest.mark.parametrize('text, expected_q', [
    ('Iski price kia h', ''), ('Iski price kya hai?', ''),
    ('Iski price kya ha', ''), ('iski price batao', ''),
    ('iska rate kya hai', ''), ('ye kitne ka hai', ''),
    ('kitny ka h', ''), ('how much is it?', ''),
    ('price', ''), ('price 2', '2'),
    ('price of JBL headphones', 'jbl headphones'),
    ('Comfort Slides ki price kia h', 'comfort slides'),
])
def test_price_variants(text, expected_q):
    intent, q=route(text)
    assert intent=='price', (text, intent, q)
    assert q==expected_q

def test_price_only_does_not_replay_photo(agent):
    b,e,state,s=agent
    e.reply(SENDER,'show all products',state)
    assert 'Product 01' in e.reply(SENDER,'details 1',state)
    out=e.reply(SENDER,'Iski price kia h',state)
    assert 'Product 01 ki current displayed price: PKR 100.00' in out
    assert 'Details for 1' not in out
    assert '/media/' not in out
    assert len(state['products'])==8
    assert 'Product 02 ki current displayed price: PKR 101.00' in e.reply(SENDER,'price 2',state)
    assert 'Product 02' in e.reply(SENDER,'Detail',state)

def test_price_before_selection_asks_which_product(agent):
    b,e,state,s=agent
    assert 'Kis product' in e.reply(SENDER,'iski price kya hai',state)

def test_prices_match_api_not_llm(tmp_path):
    c=config(tmp_path);b=Backend();s=Store(c,httpx.MockTransport(b.handle));e=Engine(s,c)
    try:
        state={}
        e.reply('923001234567', 'search JBL', state)
        assert 'JBL Headphones ki current displayed price: PKR 5900.00' in e.reply('923001234567','iski price kia h', state)
    finally:
        s.close()
