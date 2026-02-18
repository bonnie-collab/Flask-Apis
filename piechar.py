# show the distribution  of the data
scores = [40, 50, 67, 70]
labels = ["marks a","marks b", "marks c", "marks d"]
import matplotlib.pyplot as plt
plt.pie(
    scores,
    labels=labels,
    autopct='%1.1f%%',
    startangle=90
)
plt.title("distribution of the exam scores")
plt.figure(figsize=(8,5)) 


plt.xlabel("equal")


plt.show()