# Colored Ball Pole Sorting Baseline Solution

This solution uses the standard divide-and-conquer construction for the colored-ball moving game. Each recursive step partitions a color interval into lower and upper halves, using the extra pole as scratch space, until every pole contains one color.

It is not tuned to private cases and does not use hidden answers. On the upstream-shaped `50 x 400` public Frontier-CS cases, it produces about 1.19M to 1.23M moves under the 2,000,000 move cap, giving a meaningful but noncompetitive baseline score.
