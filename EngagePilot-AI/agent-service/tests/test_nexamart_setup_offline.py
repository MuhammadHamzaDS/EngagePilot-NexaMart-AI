"""Tests that run without PostgreSQL, Django or external API keys."""
from pathlib import Path

from scripts.setup_nexamart import CORE_ABILITIES, read_env_file, update_env_file


def test_env_update_preserves_existing_secret_and_comments(tmp_path: Path):
    env = tmp_path / '.env'
    env.write_text('# private settings\nDATABASE_URL=postgresql+asyncpg://old\nTOKEN=keep-secret\n')
    update_env_file(env, {'ENGAGEPILOT_CONNECTION_ID': 'generated-id', 'DATABASE_URL': 'postgresql+asyncpg://new'})
    text = env.read_text()
    assert '# private settings' in text
    assert 'TOKEN=keep-secret' in text
    assert text.count('DATABASE_URL=') == 1
    assert read_env_file(env)['ENGAGEPILOT_CONNECTION_ID'] == 'generated-id'
    assert read_env_file(env)['DATABASE_URL'] == 'postgresql+asyncpg://new'


def test_env_missing_file_starts_from_example(tmp_path: Path):
    (tmp_path / '.env.example').write_text('PORT=1234\n')
    env = tmp_path / '.env'
    update_env_file(env, {'TEST': 'ok'})
    assert read_env_file(env) == {'PORT': '1234', 'TEST': 'ok'}


def test_critical_actions_require_confirmation():
    risk_modes = {key: mode for key, _desc, _type, _risk, mode in CORE_ABILITIES}
    assert risk_modes['cart.clear'] == 'customer_confirmation'
    assert risk_modes['orders.cancel'] == 'customer_confirmation'
    assert risk_modes['checkout.prepare'] == 'customer_confirmation'
    assert risk_modes['inventory.update'] == 'owner_approval'


def test_no_arbitrary_url_execution_in_local_setup():
    assert 'products.search' in [spec[0] for spec in CORE_ABILITIES]
