"""Every change to the pay rules has to survive the clone farms again. A shorter run than sim/contribution.py, with its own secret."""
import pytest

from sim import contribution as C


@pytest.fixture(scope="module")
def short():
    old = C.ROUNDS, C.LAST
    C.ROUNDS, C.LAST = 24, 12
    yield C.world("ci")
    C.ROUNDS, C.LAST = old


@pytest.mark.parametrize("name", list(C.FARMS))
def test_a_clone_farm_gains_almost_nothing(short, name):
    rivals, copied, n, disguise = C.FARMS[name]
    base = [(m, m, None) for m in rivals] + [("own", copied, None)]
    alone = C.shares(short, "contribution", base, 7)[-1]
    farm = C.shares(short, "contribution", base + [(f"c{k}", copied, disguise or "opposite") for k in range(n)], 7)[len(rivals):].sum()
    assert farm - alone < 0.15   # the worst single run we measured was 0.132
