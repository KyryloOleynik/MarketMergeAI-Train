import pandas as pd, numpy as np
from catboost import CatBoostRegressor, Pool
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error

df_encoded = pd.read_csv(r'C:\model training\final dataset\final_datset_authentic_done.csv')

X = df_encoded.drop(columns=['price'], axis=1)
y = df_encoded['price']
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.1, random_state=42)

cat_features = ['condition', 'type', 'model', 'brand', 'brand2']

train_pool = Pool(X_train, y_train, cat_features=cat_features)
test_pool = Pool(X_test, y_test, cat_features=cat_features)

model = CatBoostRegressor(
    iterations=2500,     
    learning_rate=0.05,    
    depth=8,             
    l2_leaf_reg=3,        
    subsample=0.85,      
    random_strength=1, 
    bootstrap_type='Bernoulli',
    border_count=254,        
    one_hot_max_size=2,       
    loss_function='RMSE', 
    eval_metric='RMSE',   
    early_stopping_rounds=100,
    random_seed=42,    
    verbose=200,        
    task_type='GPU',    
    grow_policy='SymmetricTree'
)

model.fit(train_pool, eval_set=test_pool)

preds = model.predict(test_pool)
mse = mean_squared_error(y_test, preds)
rmse = np.sqrt(mse)
r2_score = model.score(X_test, y_test)
print("R²:", r2_score)
print(f'Test RMSE: {rmse:.2f}') 

importances = model.get_feature_importance(prettified=True, type='FeatureImportance')
print(importances.head(10))  

model.save_model('MarketMergeAI.cbm')