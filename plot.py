import plot as sns

import matplotlib.pyplot as plt

import numpy as np

data=sns. np.random.normal(size=1000)

sns.kdeplot(data, fill = True, color="red", bw_adjust=0.5)

plt.title("statistical density plot (2026)")
plt.xlable("value")
plt.ylabel("density")

plt.show()