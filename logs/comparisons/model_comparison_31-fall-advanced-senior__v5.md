# Model comparison: 31-fall-advanced-senior

Prompt v5, same input for every model. Projection assumes the 256 in-scope Russian sets cost about the same each (advanced sets are longer, so treat it as a lower bound).

**Official English edition (disclosed control, used for checking only):** https://www.math.toronto.edu/oz/turgor/archives/TT2009F_SAproblems.pdf, University of Toronto Tournament of Towns archive, courtesy of Andy Liu. It is a free adaptation, so 'vs official' compares facts (problem count, points, numbers), not wording.

| Model | Cost | Tokens in / out | Seconds | Own checks | vs official | Whole archive (est.) |
|---|---|---|---|---|---|---|
| `openai/gpt-6-luna` | $0.0013 | 3027 / 1744 | 22.57 | pass | match | $0.32 |

## Problem 1 (4 points)

**Russian:** 100 пиратов сыграли в карты на золотой песок, а потом каждый посчитал, сколько он в сумме выиграл либо проиграл. У каждого проигравшего хватает золота, чтобы расплатиться. За одну операцию пират может либо раздать всем поровну золота, либо получить с каждого поровну золота. Докажите, что можно за несколько таких операций добиться того, чтобы каждый получил (в сумме) свой выигрыш либо выплатил проигрыш. (Разумеется, общая сумма выигрышей равна сумме проигрышей).

**Official English (control):** One hundred pirates played cards. When the game was over, each pirate calculated the amount he won or lost. The pirates have a gold sand as a currency; each has enough to pay his debt. Gold could only change hands in the following way. Either one pirate pays an equal amount to every other pirate, or one pirate receives the same amount from every other pirate. Prove that after several such steps, it is possible for each winner to receive exactly what he has won and for each loser to pay exactly what he has lost.

- **openai/gpt-6-luna:** 100 pirates played cards for gold dust, and afterwards each worked out how much he had won or lost in total. Each loser has enough gold to pay what he owes. In one operation, a pirate can either distribute gold equally among everyone or receive equal amounts of gold from everyone. Prove that, in a finite number of such operations, it is possible for each pirate to receive (in total) his winnings or pay his losses. (Of course, the total amount won equals the total amount lost.) — *E. N. Gorinov*

## Problem 2 (6 points)

**Russian:** Из N прямоугольных плиток (возможно, неодинаковых) составлен прямоугольник с неравными сторонами. Докажите, что можно разрезать каждую плитку на две части так, чтобы из N частей можно было сложить квадрат, а из оставшихся N частей — прямоугольник.

**Official English (control):** A non-square rectangle is cut into N rectangles of various shapes and sizes. Prove that one can always cut each of these rectangles into two rectangles so that one can construct a square and rectangle, each figure consisting of N pieces.

- **openai/gpt-6-luna:** A rectangle with unequal sides is made up of $N$ rectangular tiles (which need not be identical). Prove that each tile can be cut into two pieces so that $N$ of the pieces can be used to make a square, and the remaining $N$ pieces can be used to make a rectangle. — *A. V. Shapovalov*

## Problem 3 (7 points)

**Russian:** Сфера касается всех ребер тетраэдра. Соединим точки касания на парах несмежных ребер. Докажите, что три полученные прямые пересекаются в одной точке.

**Official English (control):** Every edge of a tetrahedron is tangent to a given sphere. Prove that the three line segments joining the points of tangency of the three pairs of opposite edges of the tetrahedron are concurrent.

- **openai/gpt-6-luna:** A sphere touches all the edges of a tetrahedron. Join the points of tangency on each pair of opposite edges. Prove that the three lines obtained are concurrent. — *V. V. Proizvolov*

## Problem 4 (9 points)

**Russian:** Обозначим через [n]! произведение 1 · 11 · 111 · · · · · 11...11 | {z } — всего n сомножи- n единиц телей. Докажите, что число [n + m]! делится на произведение [n]! · [m]!.

**Official English (control):** Denote by [ n]! the product 1 · 11 · . . . · 11 . . .1| {z } n ones (n factors in total). Prove that [ n + m]! is divisible by [n]! × [m]!.

- **openai/gpt-6-luna:** Let $[n]!$ denote the product $1 \cdot 11 \cdot 111 \cdot \ldots \cdot 11\ldots11$, where the last factor has $n$ ones. Prove that the number $[n+m]!$ is divisible by the product $[n]! \cdot [m]!$. — *M. A. Bershtein*

## Problem 5 (9 points)

**Russian:** Даны треугольник XY Z и выпуклый шестиугольник ABCDEF . Стороны AB, CD и EF параллельны и равны соответственно сторонам XY , Y Z и ZX. Докажите, что площадь треугольника с вершинами в серединах сторон BC, DE и F A не меньше площади треугольника XY Z.

**Official English (control):** Let XY Z be a triangle. The convex hexagon ABCDEF is such that AB, CD and EF are parallel and equal to XY, Y Z and ZX , respectively. Prove that area of triangle with vertices at the midpoints of BC, DE and F A is no less than area of triangle XY Z .

- **openai/gpt-6-luna:** A triangle $XYZ$ and a convex hexagon $ABCDEF$ are given. The sides $AB$, $CD$ and $EF$ are parallel to and equal in length to the sides $XY$, $YZ$ and $ZX$, respectively. Prove that the area of the triangle whose vertices are the midpoints of the sides $BC$, $DE$ and $FA$ is at least the area of triangle $XYZ$. — *N. Belukhov*

## Problem 6 (12 points)

**Russian:** Оля и Максим оплатили путешествие по архипелагу из 2009 островов, где некоторые острова связаны двусторонними маршрутами катера. Они путешествуют, играя. Сначала Оля выбирает остров, на который они прилетают. Затем они путешествуют вместе на катерах, по очереди выбирая остров, на котором еще не были (первый раз выбирает Максим). Кто не сможет выбрать остров, проиграл. Докажите, что при любой схеме маршрутов Оля может выиграть, как бы ни играл Максим.

**Official English (control):** Anna and Ben decided to visit Archipelago with 2009 islands. Some pairs of islands are connected by boats which run both ways. Anna and Ben are playing during the trip: Anna chooses the first island on which they arrive by plane. Then Ben chooses the next island which they could visit. Thereafter, the two take turns choosing an island which they have not yet visited. When they arrive at an island which is connected only to islands they had already visited, whoever’s turn to choose next would be the loser. Prove that Anna could always win, regardless of the way Ben played and regardless of the way the islands were connected.

- **openai/gpt-6-luna:** Olya and Maxim have paid for a trip around an archipelago of 2009 islands, some of which are connected by two-way boat routes. They travel together as a game. First, Olya chooses the island they fly to. Then they travel together by boat, taking turns to choose an island they have not yet visited (Maxim chooses first). Whoever cannot choose an island loses. Prove that, whatever the system of routes, Olya can win, no matter how Maxim plays. — *Folklore, suggested by A. V. Shapovalov*

## Problem 7 (14 points)

**Russian:** У входа в пещеру стоит барабан, на нем по кругу через равные промежутки расположены N одинаковых с виду бочонков. Внутри каждого бочонка лежит селедка — либо головой вверх, либо головой вниз, но где как — не видно (бочонки закрыты). За один ход Али-Баба выбирает любой набор бочонков (от 1 до N штук) и переворачивает их все. После этого барабан приходит во вращение, а когда останавливается, Али-Баба не может определить, какие бочонки перевернуты. Пещера откроется, если во время вращения барабана все N селедок будут расположены головами в одну сторону. При каких N Али-Баба сможет за сколько-то ходов открыть пещеру?

**Official English (control):** At the entrance to a cave is a rotating round table. On top of the table are n identical barrels, evenly spaced along its circumference. Inside each barrel is a herring either with its head up or its head down. In a move, Ali Baba chooses from 1 to n of the barrels and turns them upside down. Then the table spins around. When it stops, it is impossible to tell which barrels have been turned over. The cave will open if the heads of the herrings in all n barrels are up or are all down. Determine all values of n for which Ali Baba can open the cave in a finite number of moves.

- **openai/gpt-6-luna:** At the entrance to a cave there is a drum, with $N$ identical-looking barrels arranged around it at equal intervals. Inside each barrel is a herring, either head up or head down, but it is not possible to see which way it is facing (the barrels are closed). On each turn, Ali Baba chooses any set of barrels (from 1 to $N$ of them) and turns them all over. The drum then starts spinning, and when it stops, Ali Baba cannot tell which barrels have been turned over. The cave will open if, at some time while the drum is spinning, all $N$ herrings are facing the same way. For which values of $N$ can Ali Baba open the cave in a finite number of turns? — *L. Braginsky, D. Fomin, P. Kogan*

## Warnings (own checks against the Russian)

- `openai/gpt-6-luna`: none

## Known differences between the official edition and the Russian

Found by running the Russian itself through the same comparison, so they are not translation errors and are not flagged:

- points differ: official [4, 6, 7, 8, 8, 10, 11], ours (from the Russian) [4, 6, 7, 9, 9, 12, 14]
- problem 2: the Russian and the official edition differ in numbers (Russian only [], official only ['2'])
- problem 3: the Russian and the official edition differ in numbers (Russian only [], official only ['3'])
- problem 4: the Russian and the official edition differ in numbers (Russian only ['111'], official only [])

## Flags against the official English edition (beyond the known differences)

- `openai/gpt-6-luna`: none
