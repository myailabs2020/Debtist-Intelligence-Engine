import time
import threading
from src.service.engine import ExperimentEngine

def test_hot_reload():
    # 1. Setup Engine with initial config
    with open("tests/temp_config.yaml", "w") as f:
        f.write("""
experiments:
  - id: "exp_1"
    name: "Test 1"
    salt: "s1"
    is_active: true
    target_countries: ["DE"]
    variants: {"control": 100}
""")
    
    engine = ExperimentEngine(config_path="tests/temp_config.yaml")
    assert len(engine.experiments) == 1
    
    # 2. Modify Config File on Disk
    with open("tests/temp_config.yaml", "w") as f:
        f.write("""
experiments:
  - id: "exp_1"
    name: "Test 1"
    salt: "s1"
    is_active: true
    target_countries: ["DE"]
    variants: {"control": 100}
  - id: "exp_2"
    name: "Test 2"
    salt: "s2"
    is_active: true
    target_countries: ["FR"]
    variants: {"control": 100}
""")
    
    # 3. Wait for Watchdog (File System Events can take a moment)
    time.sleep(1)
    
    # 4. Assert Engine updated automatically
    assert len(engine.experiments) == 2