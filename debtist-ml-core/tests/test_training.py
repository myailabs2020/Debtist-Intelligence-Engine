import pytest
import pandas as pd
import numpy as np
from src.training.trainer import CalibratedPropensityModel

def test_model_training_and_prediction():
    # Mock Data
    X = pd.DataFrame({
        'original_amount': np.random.rand(100) * 1000,
        'initial_dpd': np.random.randint(0, 100, 100),
        'country_code': np.random.choice(['DE', 'FR'], 100),
        'debtor_segment': np.random.choice(['B2B', 'B2C'], 100),
        'industry_code': np.random.choice(['A', 'B'], 100)
    })
    y = np.random.randint(0, 2, 100)
    
    # Init Model (Fast settings for test)
    model = CalibratedPropensityModel(iterations=10, depth=2)
    
    # Train
    model.fit(X, y)
    
    # Predict
    probs = model.predict_proba(X)
    
    # Assertions
    assert probs.shape == (100, 2)
    assert (probs >= 0).all() and (probs <= 1).all()
    # Check if calibration wrapper is present
    assert hasattr(model, 'calibrated_model')