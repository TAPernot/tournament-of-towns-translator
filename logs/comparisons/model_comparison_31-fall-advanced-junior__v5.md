# Model comparison: 31-fall-advanced-junior

Prompt v5, same input for every model. Projection assumes the 256 in-scope Russian sets cost about the same each (advanced sets are longer, so treat it as a lower bound).

**Official English edition (disclosed control, used for checking only):** https://www.math.toronto.edu/oz/turgor/archives/TT2009F_JAproblems.pdf, University of Toronto Tournament of Towns archive, courtesy of Andy Liu. It is a free adaptation, so 'vs official' compares facts (problem count, points, numbers), not wording.

| Model | Cost | Tokens in / out | Seconds | Own checks | vs official | Whole archive (est.) |
|---|---|---|---|---|---|---|
| `openai/gpt-6-luna` | $0.0010 | 2867 / 1363 | 12.71 | pass | match | $0.27 |

## Problem 1 (4 points)

**Russian:** В 10 одинаковых кувшинов было разлито молоко — не обязательно поровну, но каждый оказался заполнен не более, чем на 10%. За одну операцию можно выбрать кувшин и отлить из него любую часть поровну в остальные кувшины. Докажите, что не более чем за 10 таких операций можно добиться, чтобы во всех кувшинах молока стало поровну.

**Official English (control):** Each of 10 identical jars contains some milk, up to 10 percent of its capacity. At any time, we can tell the precise amount of milk in each jar. In a move, we may pour out an exact amount of milk from one jar into each of the other 9 jars, the same amount in each case. Prove that we can have the same amount of milk in each jar after at most 10 moves.

- **openai/gpt-6-luna:** Milk was poured into 10 identical pitchers—not necessarily in equal amounts—but each pitcher was filled to no more than 10%. In one operation, one may choose a pitcher and pour any amount of milk from it, divided equally among the other pitchers. Prove that in no more than 10 such operations, the milk can be made equally distributed among all the pitchers. — *E. N. Gorinov*

## Problem 2 (6 points)

**Russian:** У Миши есть 1000 одинаковых кубиков, у каждого из которых одна пара противоположных граней белая, вторая — синяя, третья — красная. Он собрал из них большой куб 10×10×10, прикладывая кубики друг к другу одноцветными гранями. Докажите, что у большого куба есть одноцветная грань.

**Official English (control):** Mike has 1000 unit cubes. Each has 2 opposite red faces, 2 opposite blue faces and 2 opposite white faces. Mike assembles them into a 10 × 10 × 10 cube. Whenever two unit cubes meet face to face, these two faces have the same colour. Prove that an entire face of the 10 × 10 × 10 cube has the same colour.

- **openai/gpt-6-luna:** Misha has 1000 identical cubes, each of which has one pair of opposite faces white, a second pair blue and a third pair red. He has assembled them into a large cube measuring $10 \times 10 \times 10$, placing the smaller cubes together with faces of the same colour touching. Prove that the large cube has a monochromatic face. — *M. V. Murashkin*

## Problem 3 (6 points)

**Russian:** Найдите все такие натуральные числа a и b, что (a + b2 )(b + a2 ) является целой степенью двойки.

**Official English (control):** Find all positive integers a and b such that (a + b2)(b + a2) = 2m for some integer m.

- **openai/gpt-6-luna:** Find all positive integers $a$ and $b$ such that $(a+b^2)(b+a^2)$ is an integer power of 2. — *V. V. Proizvolov*

## Problem 4 (6 points)

**Russian:** На сторонах BC и CD ромба ABCD взяли точки P и Q соответственно так, что BP = CQ. Докажите, что точка пересечения медиан треугольника AP Q лежит на диагонали BD ромба.

**Official English (control):** Let ABCD be a rhombus. P is a point on side BC and Q is a point on side CD such that BP = CQ. Prove that centroid of triangle AP Q lies on the segment BD.

- **openai/gpt-6-luna:** Points $P$ and $Q$ are taken on sides $BC$ and $CD$ of rhombus $ABCD$, respectively, so that $BP=CQ$. Prove that the centroid of triangle $APQ$ lies on diagonal $BD$ of the rhombus. — *V. V. Proizvolov*

## Problem 5 (9 points)

**Russian:** Из гирек весами 1 г, 2 г, . . . , N г требуется выбрать несколько (больше одной) с суммарным весом, равным среднему весу оставшихся гирек. Докажите, что
а) это можно сделать, если N + 1 — квадрат целого числа;
б) если это можно сделать, то N + 1 — квадрат целого числа.

**Official English (control):** We have N objects with weights 1, 2, . . . , N grams. We wish to choose two or more of these objects so that the total weight of the chosen objects is equal to average weight of the remaining objects. Prove that (a) [2] if N + 1 is a perfect square, then the task is possible; (b) [6] if the task is possible, then N + 1 is a perfect square.

- **openai/gpt-6-luna:** From weights of 1 g, 2 g, ..., $N$ g, several (more than one) must be chosen so that their total weight is equal to the average weight of the remaining weights. Prove that
(a) this can be done if $N+1$ is the square of an integer;
(b) if this can be done, then $N+1$ is the square of an integer. — *A. V. Shapovalov*

## Problem 6 (10 points)

**Russian:** На клетчатую плоскость положили 2009 одинаковых квадратов, стороны которых идут по сторонам клеток. Затем отметили все клетки, которые покрыты нечетным числом квадратов. Докажите, что отмеченных клеток не меньше, чем клеток в одном квадрате.

**Official English (control):** On an infinite chessboard are placed 2009 n × n cardboard pieces such that each of them covers exactly n2 cells of the chessboard. Prove that the number of cells of the chessboard which are covered by odd numbers of cardboard pieces is at least n2.

- **openai/gpt-6-luna:** 2009 identical squares were placed on a grid, with their sides along grid lines. Then all the cells covered by an odd number of squares were marked. Prove that the number of marked cells is at least the number of cells in one square. — *I. Pak, Yu. Rabinovich*

## Problem 7 (14 points)

**Russian:** Оля и Максим оплатили путешествие по архипелагу из 2009 островов, где некоторые острова связаны двусторонними маршрутами катера. Они путешествуют, играя. Сначала Оля выбирает остров, на который они прилетают. Затем они путешествуют вместе на катерах, по очереди выбирая остров, на котором еще не были (первый раз выбирает Максим). Кто не сможет выбрать остров, проиграл. Докажите, что при любой схеме маршрутов Оля может выиграть, как бы ни играл Максим.

**Official English (control):** Anna and Ben decided to visit Archipelago with 2009 islands. Some pairs of islands are connected by boats which run both ways. Anna and Ben are playing during the trip: Anna chooses the first island on which they arrive by plane. Then Ben chooses the next island which they could visit. Thereafter, the two take turns choosing an island which they have not yet visited. When they arrive at an island which is connected only to islands they had already visited, whoever’s turn to choose next would be the loser. Prove that Anna could always win, regardless of the way Ben played and regardless of the way the islands were connected.

- **openai/gpt-6-luna:** Olga and Maxim have paid for a trip around an archipelago of 2009 islands, some of which are connected by two-way boat routes. They travel together and play a game. First, Olga chooses the island they fly to. Then they travel together by boat, taking turns to choose an island they have not yet visited (Maxim chooses first). Whoever cannot choose an island loses. Prove that, whatever the route network, Olga can win, however Maxim plays. — *Folklore, proposed by A. V. Shapovalov*

## Warnings (own checks against the Russian)

- `openai/gpt-6-luna`: none

## Known differences between the official edition and the Russian

Found by running the Russian itself through the same comparison, so they are not translation errors and are not flagged:

- points differ: official [4, 6, 6, 6, 8, 9, 12], ours (from the Russian) [4, 6, 6, 6, 9, 10, 14]
- problem 1: the Russian and the official edition differ in numbers (Russian only [], official only ['9'])
- problem 2: the Russian and the official edition differ in numbers (Russian only [], official only ['2'])
- problem 5: the Russian and the official edition differ in numbers (Russian only [], official only ['6'])

## Flags against the official English edition (beyond the known differences)

- `openai/gpt-6-luna`: none
