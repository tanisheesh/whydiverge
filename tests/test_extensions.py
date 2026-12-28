"""C code that is loaded into the program, with pandas as the example."""

import subprocess
import sys

import pytest

from tests.conftest import Runner, text

PANDAS = """\
import gc
import datetime
import pandas as pd
from pandas import NaT, Timestamp
days = pd.date_range("2024-01-01", periods=3)
frame = pd.DataFrame({"day": days, "x": [3, 1, 2]}).sort_values("x")
print(frame.to_string(), frame["day"].max(), NaT)
stamps = [Timestamp(datetime.datetime(2024, 1, n)) for n in range(1, 9)]
print(all(isinstance(s, datetime.datetime) for s in stamps), stamps[0].to_pydatetime())
del stamps, frame
gc.collect()
"""


@pytest.mark.parametrize("controls", [(), ("clock",)])
def test_c_code_can_extend_datetime(run: Runner, controls: tuple[str, ...]) -> None:
    """pandas builds C types on ``datetime``, and they crash on top of a Python class."""
    traced = text(run(PANDAS, *controls))
    plain = subprocess.run(
        [sys.executable, "-c", PANDAS], capture_output=True, text=True, check=True
    )
    assert traced == plain.stdout.strip()


def test_pandas_sample_is_controlled(run: Runner) -> None:
    source = "import pandas as pd\nprint(pd.Series(range(10**4)).sample(5).tolist())\n"
    assert text(run(source)) != text(run(None))
    assert text(run(None, "rng")) == text(run(None, "rng"))


def test_clock_stays_controlled_around_extension_modules(run: Runner) -> None:
    """Modules that C code imports, and the program itself, still get the controlled class."""
    source = """\
    import pandas, datetime
    from pandas.core.indexes import datetimes
    print(datetime.datetime.now(), datetime.date.today())
    print(datetimes.dt.datetime is datetime.datetime)
    """
    assert text(run(source, "clock")) == text(run(None, "clock"))
    assert text(run(None, "clock")).endswith("True")
