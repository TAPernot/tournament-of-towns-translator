# Model comparison: 31-fall-basic-senior

Prompt v5, same input for every model. Projection assumes the 256 in-scope Russian sets cost about the same each (advanced sets are longer, so treat it as a lower bound).

**Official English edition (disclosed control, used for checking only):** https://www.math.toronto.edu/oz/turgor/archives/TT2009F_SOproblems.pdf, University of Toronto Tournament of Towns archive, courtesy of Andy Liu. It is a free adaptation, so 'vs official' compares facts (problem count, points, numbers), not wording.

| Model | Cost | Tokens in / out | Seconds | Own checks | vs official | Whole archive (est.) |
|---|---|---|---|---|---|---|
| `openai/gpt-6-luna` | $0.0000 | None / None | None | pass | match | $0.00 |

## Problem 1 (4 points)

**Russian:** Семизначный код, состоящий из семи различных цифр, назовем хорошим. Паролем сейфа является хороший код. Известно, что сейф откроется, если введен хороший код и на каком-нибудь месте цифра кода совпала с соответствующей цифрой пароля. Можно ли гарантированно открыть сейф быстрее чем за 7 попыток?

**Official English (control):** A 7-digit passcode is called good if all digits are different. A safe has a good passcode, and it opens if seven digits are entered and one of the digits matches the corresponding digit of the passcode. Is there a method of opening the safe box with an unknown passcode using less than 7 attempts?

- **openai/gpt-6-luna:** A seven-digit code consisting of seven distinct digits will be called good. The safe's password is a good code. It is known that the safe will open if a good code is entered and, in at least one position, the digit in the code matches the corresponding digit in the password. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*

## Problem 2 (4 points)

**Russian:** В пространстве расположена замкнутая шестизвенная ломаная ABCDEF, противоположные звенья которой параллельны (AB || DE, BC || EF и CD || FA). При этом AB не равно DE. Докажите, что все звенья ломаной лежат в одной плоскости.

**Official English (control):** A, B, C, D, E and F are points in space such that AB is parallel to DE, BC is parallel to EF , CD is parallel to F A, but AB ⁄= DE. Prove that all six points lie in the same plane.

- **openai/gpt-6-luna:** In space, there is a closed six-segment polygonal line $ABCDEF$ whose opposite segments are parallel ($AB \parallel DE$, $BC \parallel EF$ and $CD \parallel FA$). Also, $AB \ne DE$. Prove that all the segments of the polygonal line lie in the same plane. — *V. V. Proizvolov*

## Problem 3 (4 points)

**Russian:** Существуют ли такие натуральные числа a, b, c, d, что a^3 + b^3 + c^3 + d^3 = 100^{100}?

**Official English (control):** Are there positive integers a, b, c and d such that a3 + b3 + c3 + d3 = 100100?

- **openai/gpt-6-luna:** Do there exist positive integers $a$, $b$, $c$, $d$ such that $a^3 + b^3 + c^3 + d^3 = 100^{100}$? — *M. V. Murashkin*

## Problem 4 (4 points)

**Russian:** На сторонах правильного 2009-угольника отметили по точке. Эти точки являются вершинами 2009-угольника площади S. Каждую из отмеченных точек отразили относительно середины стороны, на которой эта точка лежит. Докажите, что 2009-угольник с вершинами в отраженных точках также имеет площадь S.

**Official English (control):** A point is chosen on each side of a regular 2009-gon. Let S be the area of the 2009-gon with vertices at these points. For each of the chosen points, reflect it across the midpoint of its side. Prove that the 2009-gon with vertices at the images of these reflections also has area S.

- **openai/gpt-6-luna:** A point is marked on each side of a regular 2009-gon. These points are the vertices of a 2009-gon of area $S$. Reflect each marked point in the midpoint of the side on which it lies. Prove that the 2009-gon whose vertices are the reflected points also has area $S$. — *P. A. Kozhevnikov*

## Problem 5 (5 points)

**Russian:** В стране две столицы и несколько городов, некоторые из них соединены дорогами. Среди дорог есть платные. Известно, что на любом пути из южной столицы в северную имеется не меньше десяти платных дорог. Докажите, что все платные дороги можно раздать десяти компаниям так, чтобы на любом пути из южной столицы в северную имелись дороги каждой из компаний.

**Official English (control):** A country has two capitals and several towns. Some of them are connected by roads. Some of the roads are toll roads where a fee is charged for driving along them. It is known that any route from the south capital to the north capital contains at least ten toll roads. Prove that all toll roads can be distributed among ten companies so that anybody driving from the south capital to the north capital must pay each of these companies.

- **openai/gpt-6-luna:** There are two capitals and several towns in a country, some of which are connected by roads. Some of the roads are toll roads. It is known that every route from the southern capital to the northern capital contains at least ten toll roads. Prove that all the toll roads can be distributed among ten companies so that every route from the southern capital to the northern capital contains roads belonging to each company. — *I. V. Netay, D. V. Baranov*

## Footnote

**Russian:** Примечание: a^3 + b^3 + c^3 + d^3 = 100^{100}? означает: сумма кубов чисел a, b, c, d равна 100 в сотой степени.

- **openai/gpt-6-luna:** Note: $a^3 + b^3 + c^3 + d^3 = 100^{100}$? means that the sum of the cubes of the numbers $a$, $b$, $c$ and $d$ is equal to 100 to the hundredth power.

## Warnings (own checks against the Russian)

- `openai/gpt-6-luna`: none

## Known differences between the official edition and the Russian

Found by running the Russian itself through the same comparison, so they are not translation errors and are not flagged:

- problem 2: the Russian and the official edition differ in numbers (Russian only [], official only ['6'])
- problem 5: the Russian and the official edition differ in numbers (Russian only [], official only ['10', '2'])

## Flags against the official English edition (beyond the known differences)

- `openai/gpt-6-luna`: none
