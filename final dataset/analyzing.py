import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt

df = pd.read_csv(r'C:\model training\final dataset\final_datset_authentic_done.csv')


# for condition in list(df['condition'].unique()):
#     df_new = df[df['condition'] == condition]
#     plt.figure(figsize=(8, 5))
#     sns.boxplot(x='brand', y='price', data=df_new)
#     plt.title(f'Состояние {condition}')
#     plt.xlabel(f'Бренд')
#     plt.ylabel('Цена')
#     plt.show()