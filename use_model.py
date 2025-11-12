from catboost import CatBoostRegressor
import pandas as pd

olx_sample = {
    'condition': 'new',
    'type': 'jacket',
    'model': 'Maya',
    'brand': 'Moncler',
    'is_special': 0.0 
}

model = CatBoostRegressor()
model.load_model('MarketMergeAI.cbm')
X_new = pd.DataFrame([olx_sample])

price_pred = model.predict(X_new)
print(f"Оценочная цена: ${price_pred[0]:.2f} USD")
print(f"Оценка ИИ: {price_pred[0]*41.76:.0f} грн")