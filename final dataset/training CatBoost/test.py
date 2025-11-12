import pandas as pd
from catboost import CatBoostRegressor, Pool
from sklearn.metrics import r2_score

model = CatBoostRegressor()
model.load_model('MarketMergeAI.cbm')

print("Имена фич модели:", model.feature_names_)
print("Индексы категориальных фич:", model.get_cat_feature_indices())

X_test = pd.read_csv(r'C:\model training\final dataset\final_datset_authentic_done.csv', sep=',', encoding='utf-8')

print("Размер до pop:", X_test.shape)
print("Столбцы:", X_test.columns.tolist())

if 'price' in X_test.columns:
    y_test = X_test.pop('price')
    y_test = pd.to_numeric(y_test, errors='coerce')
    y_test = y_test.dropna()
    X_test = X_test.loc[y_test.index] 

cat_columns = ['condition', 'type', 'model', 'brand', 'brand2']
for col in cat_columns:
    if col in X_test.columns:
        X_test[col] = X_test[col].fillna('-').astype(str)
        X_test[col] = X_test[col].replace('nan', '-')

numeric_cols = ['is_special']
for col in numeric_cols:
    if col in X_test.columns:
        X_test[col] = pd.to_numeric(X_test[col], errors='coerce')
        if X_test[col].isnull().sum() > 0:
            X_test[col] = X_test[col].fillna(0)  
    else:
        print(f"Добавляем отсутствующую 'is_special' как 0")
        X_test['is_special'] = 0

expected_features = model.feature_names_
if expected_features is not None:
    X_test = X_test.reindex(columns=expected_features, fill_value=0) 

cat_indices = [X_test.columns.get_loc(col) for col in cat_columns if col in X_test.columns]

test_pool = Pool(X_test, cat_features=cat_indices)
predictions = model.predict(test_pool)

valid_idx = ~y_test.isna()
accuracy = r2_score(y_test[valid_idx], predictions[valid_idx])
print(f'R^2: {accuracy}')
