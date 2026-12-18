# Car safe-distance check on a 3-node Ray cluster

**Upload a straight-down (satellite / drone) photo of a road -> see which cars are closer
than 1 m to the car in front or behind them in the same lane.**

## Team
SCx61 Distributed Computing - Faculty of Computers and AI, Benha University - Fall 2026

Yossif Gomaa (leader), Mohamed Ayman, Mahmoud Yousry, Mohamed Hany, Mostafa Mohamed, Ahmed Sameh

## The problem
Following too closely is a common cause of rear-end crashes. Checking thousands of aerial
photos with a neural network is too slow for one process, so we spread the work over a
3-node Ray cluster.

_(The full README with all 12 sections comes in the last commit.)_
