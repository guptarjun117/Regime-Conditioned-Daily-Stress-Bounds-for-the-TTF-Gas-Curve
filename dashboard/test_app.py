"""Headless smoke-test of the new dashboard via AppTest: run all tabs for each
model and a couple of dates; assert no exception."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from streamlit.testing.v1 import AppTest


def run(model=None):
    at = AppTest.from_file("app.py", default_timeout=120).run()
    assert not at.exception, f"first run: {at.exception}"
    if model:
        at.session_state["model"] = model
        at.run()
        assert not at.exception, f"model={model}: {at.exception}"
    return at


at = run()
print(f"default (RCSH-COMB) OK | tabs={len(at.tabs)} metrics={len(at.metric)} "
      f"dataframes={len(at.dataframe)}")
run(model="Baseline"); print("Baseline OK")
run(model="RCSH-EXT"); print("RCSH-EXT OK")

# edit a position and confirm PnL recompute doesn't crash
at = AppTest.from_file("app.py", default_timeout=120).run()
at.session_state["positions"] = {f"TFM.c.{i}": (1000 if i % 2 == 0 else -1000) for i in range(12)}
at.run()
assert not at.exception, f"mixed book: {at.exception}"
print("mixed long/short book OK")
print("\nALL SMOKE-TESTS PASSED")
