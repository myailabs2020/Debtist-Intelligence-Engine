import yaml
import os
import logging
import threading
from typing import List, Dict, Optional, Set, Union

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

from src.models.experiment import ExperimentConfig, ExperimentDecision
from src.logic.eligibility import EligibilityEngine
from src.core.allocator import TrafficAllocator
from src.io.logger import AsyncExperimentLogger

# Setup Module Logger
logger = logging.getLogger("ExperimentEngine")
logger.setLevel(logging.INFO)

class ConfigHandler(FileSystemEventHandler):
    """
    Watchdog handler to trigger reload on file modification.
    """
    def __init__(self, engine):
        self.engine = engine

    def on_modified(self, event):
        if event.src_path.endswith("active_experiments.yaml"):
            logger.info("Configuration change detected. Triggering Hot Reload...")
            self.engine.reload_config()

class ExperimentEngine:
    """
    The Central Brain of the Experimentation Platform.
    Thread-safe, Observable, and Dynamic.
    """
    def __init__(self, config_path="config/active_experiments.yaml", gcp_project: Optional[str] = None):
        self.config_path = os.path.abspath(config_path)
        self.experiments: List[ExperimentConfig] = []
        self._lock = threading.RLock() # Safety for hot reloading
        
        # Initialize Async Non-Blocking Logger
        # (Pass gcp_project to enable BigQuery, else stdout)
        self.logger = AsyncExperimentLogger(project_id=gcp_project)
        
        # Load initial config
        self.reload_config()
        
        # Setup File Watcher for Hot Reloading
        self._observer = Observer()
        if os.path.exists(os.path.dirname(self.config_path)):
            self._observer.schedule(
                ConfigHandler(self), 
                path=os.path.dirname(self.config_path), 
                recursive=False
            )
            self._observer.start()
        else:
            logger.warning(f"Config directory not found: {self.config_path}. Hot reload disabled.")

    def reload_config(self):
        """
        Parses the YAML file and updates the experiment list in memory.
        Thread-safe operation.
        """
        if not os.path.exists(self.config_path):
            logger.warning(f"Config file not found at {self.config_path}")
            return

        try:
            with open(self.config_path, 'r') as f:
                data = yaml.safe_load(f)
            
            new_exps = []
            for raw_exp in data.get("experiments", []):
                try:
                    # Pydantic validation happens here (Sum check, range check, etc.)
                    new_exps.append(ExperimentConfig(**raw_exp))
                except Exception as e:
                    logger.error(f"Skipping invalid experiment '{raw_exp.get('id', 'unknown')}': {e}")
            
            with self._lock:
                self.experiments = new_exps
                
            logger.info(f"✅ Reloaded {len(self.experiments)} active experiments.")
            
        except Exception as e:
            logger.error(f"Failed to reload config: {e}")

    def make_decision(self, case_id: str, context: dict) -> ExperimentDecision:
        """
        Single-Decision Entrypoint.
        Evaluates experiments in order and returns the first match (Exclusive Strategy).
        """
        decisions = self._evaluate(case_id, context, stop_after_first=True)
        if decisions:
            return decisions[0]
        
        # Default Fallback
        return ExperimentDecision(variant="control", is_participating=False)

    def make_decision_multi_layer(self, case_id: str, context: dict) -> List[ExperimentDecision]:
        """
        Multi-Layer Entrypoint.
        Evaluates all experiments, respecting Layer Mutual Exclusion.
        Returns one decision per occupied layer.
        """
        return self._evaluate(case_id, context, stop_after_first=False)

    def _evaluate(self, case_id: str, context: dict, stop_after_first: bool) -> List[ExperimentDecision]:
        """
        Internal evaluation logic containing all optimizations:
        1. Universal Holdout
        2. Forced Overrides (QA)
        3. Unit Abstraction (Case vs Debtor)
        4. Shadow Mode
        5. Layering
        """
        decisions = []
        occupied_layers = set()

        # OPTIMIZATION: Universal Holdout (Global Safety)
        # 1% of traffic is never experimented on, to track long-term platform health.
        if TrafficAllocator.is_universal_holdout(case_id):
            # We treat this as a decision to stay in control
            # We log it so we can exclude them from analysis later
            decision = ExperimentDecision(variant="control", is_participating=False)
            self.logger.log_assignment(case_id, decision, context, is_holdout=True)
            
            # If universal holdout, we stop immediately for this case
            if stop_after_first:
                return [decision]
            # For multi-layer, usually holdout applies to EVERYTHING
            return [decision]

        # Acquire lock to ensure config doesn't change mid-evaluation
        with self._lock:
            current_experiments = list(self.experiments)

        for exp in current_experiments:
            
            # OPTIMIZATION: Layering / Mutual Exclusion
            if exp.layer_id in occupied_layers:
                continue

            # --- 1. Forced Exclusion (Blocklist) ---
            if case_id in exp.force_exclusion:
                continue 

            # --- 2. Forced Inclusion (Allowlist - QA Override) ---
            forced_variant = None
            for variant, case_set in exp.force_inclusion.items():
                if case_id in case_set:
                    forced_variant = variant
                    break
            
            if forced_variant:
                decision = ExperimentDecision(
                    experiment_id=exp.id,
                    variant=forced_variant,
                    is_participating=True
                )
                self.logger.log_assignment(case_id, decision, context)
                decisions.append(decision)
                occupied_layers.add(exp.layer_id)
                
                if stop_after_first: return decisions
                continue # Next experiment

            # --- 3. Eligibility Checks (Targeting) ---
            if EligibilityEngine.check_eligibility(context, exp):
                
                # OPTIMIZATION: Randomization Unit Abstraction
                # Hash on 'debtor_id' if consistency across cases is required
                unit_id = case_id
                if exp.randomization_unit == "debtor_id":
                    unit_id = context.get("debtor_id")
                    if not unit_id:
                        # Missing required unit, skip experiment
                        continue

                # --- 4. Traffic Allocation ---
                assigned_variant = TrafficAllocator.allocate(unit_id, exp.dict())
                
                # --- 5. Shadow Mode (Risk Management) ---
                # If active, we log the 'assigned' variant but return 'control'
                final_variant = assigned_variant
                if exp.is_shadow_mode:
                    final_variant = "control"

                decision = ExperimentDecision(
                    experiment_id=exp.id,
                    variant=final_variant,
                    is_participating=True
                )

                # Log metadata for Shadow Analysis
                log_context = context.copy()
                log_context['is_shadow'] = exp.is_shadow_mode
                log_context['shadow_original_variant'] = assigned_variant
                
                self.logger.log_assignment(case_id, decision, log_context)
                
                decisions.append(decision)
                occupied_layers.add(exp.layer_id)

                if stop_after_first: return decisions

        # If no experiments matched
        if not decisions:
             return [ExperimentDecision(variant="control", is_participating=False)]

        return decisions

    def stop(self):
        """Cleanup resources."""
        if self._observer:
            self._observer.stop()
            self._observer.join()