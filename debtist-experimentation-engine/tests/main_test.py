from src.service.engine import ExperimentEngine

engine = ExperimentEngine()

# Case: High Risk German B2C (Should match experiment)
context = {"country_code": "DE", "debtor_segment": "B2C", "risk_decile": 9}
decision = engine.make_decision("CASE_99999", context)

print(f"Action: {decision.variant}") # Likely "control" (95%) or "treatment_skip" (5%)