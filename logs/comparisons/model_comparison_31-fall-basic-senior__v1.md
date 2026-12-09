# Model comparison: 31-fall-basic-senior

Prompt v1, same input for every model. Projection assumes the 256 in-scope Russian sets cost about the same each (advanced sets are longer, so treat it as a lower bound).

**Official English edition (disclosed control, used for checking only):** https://www.math.toronto.edu/oz/turgor/archives/TT2009F_SOproblems.pdf, University of Toronto Tournament of Towns archive, courtesy of Andy Liu. It is a free adaptation, so 'vs official' compares facts (problem count, points, numbers), not wording.

| Model | Cost | Tokens in / out | Seconds | Own checks | vs official | Whole archive (est.) |
|---|---|---|---|---|---|---|
| `anthropic/claude-haiku-5.5` | $0.0011 | 1734 / 1814 | 7.69 | pass | match | $0.28 |
| `anthropic/claude-sonnet-5.5` | $0.0112 | 1734 / 774 | 5.53 | pass | match | $2.87 |
| `deepseek/deepseek-v4.1-flash` | $0.0016 | 1297 / 3244 | 14.62 | pass | match | $0.42 |
| `google/gemini-2.5-flash` | $0.0020 | 1292 / 655 | 3.14 | pass | match | $0.52 |
| `google/gemini-3.8-flash` | $0.0084 | 1291 / 1992 | 14.01 | pass | match | $2.16 |
| `openai/gpt-6-luna` | $0.0007 | 1226 / 1048 | 9.02 | pass | match | $0.17 |

## Problem 1 (4 points)

**Russian:** Семизначный код, состоящий из семи различных цифр, назовем хорошим. Паролем сейфа является хороший код. Известно, что сейф откроется, если введен хороший код и на каком-нибудь месте цифра кода совпала с соответствующей цифрой пароля. Можно ли гарантированно открыть сейф быстрее чем за 7 попыток?

**Official English (control):** A 7-digit passcode is called good if all digits are different. A safe has a good passcode, and it opens if seven digits are entered and one of the digits matches the corresponding digit of the passcode. Is there a method of opening the safe box with an unknown passcode using less than 7 attempts?

- **anthropic/claude-haiku-5.5:** A seven-digit code consisting of seven different digits is called good. The password of a safe is a good code. It is known that the safe will open if a good code is entered and, in some position, the digit of the code coincides with the digit of the password in the corresponding position. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*
- **anthropic/claude-sonnet-5.5:** A seven-digit code consisting of seven different digits will be called good. The password of a safe is a good code. It is known that the safe will open if a good code is entered and in some position the digit of the code coincides with the corresponding digit of the password. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*
- **deepseek/deepseek-v4.1-flash:** A seven-digit code consisting of seven distinct digits will be called good. The password of the safe is a good code. It is known that the safe will open if a good code is entered and in some position the digit of the code coincides with the corresponding digit of the password. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*
- **google/gemini-2.5-flash:** A seven-digit code consisting of seven distinct digits is called good. The safe's password is a good code. It is known that the safe will open if a good code is entered and a digit of the code matches the corresponding digit of the password in at least one position. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*
- **google/gemini-3.8-flash:** A seven-digit code consisting of seven distinct digits is called good. The safe's password is a good code. It is known that the safe will open if a good code is entered that matches the password in at least one position. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*
- **openai/gpt-6-luna:** A seven-digit code consisting of seven different digits is called good. The safe’s password is a good code. It is known that the safe will open if a good code is entered and, in at least one position, the digit in the code matches the corresponding digit in the password. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*

## Problem 2 (4 points)

**Russian:** В пространстве расположена замкнутая шестизвенная ломаная ABCDEF, противоположные звенья которой параллельны (AB || DE, BC || EF и CD || FA). При этом AB не равно DE. Докажите, что все звенья ломаной лежат в одной плоскости.

**Official English (control):** A, B, C, D, E and F are points in space such that AB is parallel to DE, BC is parallel to EF , CD is parallel to F A, but AB ⁄= DE. Prove that all six points lie in the same plane.

- **anthropic/claude-haiku-5.5:** In space there is a closed six-segment polygonal line $ABCDEF$, in which opposite segments are parallel ($AB \parallel DE$, $BC \parallel EF$ and $CD \parallel FA$). Moreover, $AB \ne DE$. Prove that all segments of the polygonal line lie in one plane. — *V. V. Proizvolov*
- **anthropic/claude-sonnet-5.5:** In space there is a closed polygonal line $ABCDEF$ with six segments, whose opposite segments are parallel ($AB \parallel DE$, $BC \parallel EF$ and $CD \parallel FA$). Also, $AB \ne DE$. Prove that all the segments of the polygonal line lie in one plane. — *V. V. Proizvolov*
- **deepseek/deepseek-v4.1-flash:** In space there is a closed six-segment polygonal line $ABCDEF$ whose opposite segments are parallel ($AB \parallel DE$, $BC \parallel EF$, and $CD \parallel FA$). Moreover, $AB \ne DE$. Prove that all segments of the polygonal line lie in one plane. — *V. V. Proizvolov*
- **google/gemini-2.5-flash:** A closed polygonal line $ABCDEF$ with six segments is located in space, such that its opposite segments are parallel ($AB \parallel DE$, $BC \parallel EF$, and $CD \parallel FA$). Also, $AB \ne DE$. Prove that all segments of the polygonal line lie in a single plane. — *V. V. Proizvolov*
- **google/gemini-3.8-flash:** A closed six-segment polygonal line $ABCDEF$ is given in space, whose opposite segments are parallel ($AB \parallel DE$, $BC \parallel EF$, and $CD \parallel FA$). Furthermore, $AB \ne DE$. Prove that all segments of the polygonal line lie in the same plane. — *V. V. Proizvolov*
- **openai/gpt-6-luna:** A closed six-segment polygonal line $ABCDEF$ lies in space, and its opposite segments are parallel ($AB \parallel DE$, $BC \parallel EF$, and $CD \parallel FA$). Also, $AB \ne DE$. Prove that all the segments of the polygonal line lie in one plane. — *V. V. Proizvolov*

## Problem 3 (4 points)

**Russian:** Существуют ли такие натуральные числа a, b, c, d, что a^3 + b^3 + c^3 + d^3 = 100^{100}?

**Official English (control):** Are there positive integers a, b, c and d such that a3 + b3 + c3 + d3 = 100100?

- **anthropic/claude-haiku-5.5:** Do there exist positive integers $a$, $b$, $c$, $d$ such that $a^3 + b^3 + c^3 + d^3 = 100^{100}$? — *M. V. Murashkin*
- **anthropic/claude-sonnet-5.5:** Do there exist positive integers $a$, $b$, $c$, $d$ such that $a^3 + b^3 + c^3 + d^3 = 100^{100}$? — *M. V. Murashkin*
- **deepseek/deepseek-v4.1-flash:** Do there exist positive integers $a$, $b$, $c$, $d$ such that $a^3 + b^3 + c^3 + d^3 = 100^{100}$? — *M. V. Murashkin*
- **google/gemini-2.5-flash:** Do there exist positive integers $a, b, c, d$ such that $a^3 + b^3 + c^3 + d^3 = 100^{100}$? — *M. V. Murashkin*
- **google/gemini-3.8-flash:** Do there exist positive integers $a$, $b$, $c$, $d$ such that $a^3 + b^3 + c^3 + d^3 = 100^{100}$? — *M. V. Murashkin*
- **openai/gpt-6-luna:** Do there exist positive integers $a$, $b$, $c$, and $d$ such that $a^3 + b^3 + c^3 + d^3 = 100^{100}$? — *M. V. Murashkin*

## Problem 4 (4 points)

**Russian:** На сторонах правильного 2009-угольника отметили по точке. Эти точки являются вершинами 2009-угольника площади S. Каждую из отмеченных точек отразили относительно середины стороны, на которой эта точка лежит. Докажите, что 2009-угольник с вершинами в отраженных точках также имеет площадь S.

**Official English (control):** A point is chosen on each side of a regular 2009-gon. Let S be the area of the 2009-gon with vertices at these points. For each of the chosen points, reflect it across the midpoint of its side. Prove that the 2009-gon with vertices at the images of these reflections also has area S.

- **anthropic/claude-haiku-5.5:** On the sides of a regular 2009-gon, one point is marked on each side. These marked points are the vertices of a 2009-gon of area $S$. Each of the marked points is reflected in the midpoint of the side on which it lies. Prove that the 2009-gon whose vertices are the reflected points also has area $S$. — *P. A. Kozhevnikov*
- **anthropic/claude-sonnet-5.5:** On each side of a regular 2009-gon a point was marked. These points are the vertices of a 2009-gon of area $S$. Each of the marked points was reflected in the midpoint of the side on which this point lies. Prove that the 2009-gon with vertices at the reflected points also has area $S$. — *P. A. Kozhevnikov*
- **deepseek/deepseek-v4.1-flash:** On the sides of a regular 2009-gon, one point is marked on each side. These points are the vertices of a 2009-gon of area $S$. Each of the marked points was reflected with respect to the midpoint of the side on which this point lies. Prove that the 2009-gon with vertices at the reflected points also has area $S$. — *P. A. Kozhevnikov*
- **google/gemini-2.5-flash:** A point is marked on each side of a regular 2009-gon. These points are the vertices of a 2009-gon with area $S$. Each of the marked points is reflected with respect to the midpoint of the side on which it lies. Prove that the 2009-gon with vertices at the reflected points also has area $S$. — *P. A. Kozhevnikov*
- **google/gemini-3.8-flash:** A point is chosen on each side of a regular 2009-gon. These points are the vertices of a 2009-gon of area $S$. Each of the chosen points is reflected across the midpoint of the side on which it lies. Prove that the 2009-gon with vertices at the reflected points also has area $S$. — *P. A. Kozhevnikov*
- **openai/gpt-6-luna:** A point is marked on each side of a regular 2009-gon. These points are the vertices of a 2009-gon of area $S$. Each marked point is reflected about the midpoint of the side on which it lies. Prove that the 2009-gon whose vertices are the reflected points also has area $S$. — *P. A. Kozhevnikov*

## Problem 5 (5 points)

**Russian:** В стране две столицы и несколько городов, некоторые из них соединены дорогами. Среди дорог есть платные. Известно, что на любом пути из южной столицы в северную имеется не меньше десяти платных дорог. Докажите, что все платные дороги можно раздать десяти компаниям так, чтобы на любом пути из южной столицы в северную имелись дороги каждой из компаний.

**Official English (control):** A country has two capitals and several towns. Some of them are connected by roads. Some of the roads are toll roads where a fee is charged for driving along them. It is known that any route from the south capital to the north capital contains at least ten toll roads. Prove that all toll roads can be distributed among ten companies so that anybody driving from the south capital to the north capital must pay each of these companies.

- **anthropic/claude-haiku-5.5:** A country has two capitals and several cities, some of which are connected by roads. Some of the roads are toll roads. It is known that on any route from the southern capital to the northern capital there are at least ten toll roads. Prove that all the toll roads can be allocated to ten companies so that on any route from the southern capital to the northern capital there are roads belonging to each of the companies. — *I. V. Netay, D. V. Baranov*
- **anthropic/claude-sonnet-5.5:** A country has two capitals and several cities, some of which are connected by roads. Some of the roads are toll roads. It is known that on any path from the southern capital to the northern capital there are at least ten toll roads. Prove that all the toll roads can be distributed among ten companies so that on any path from the southern capital to the northern capital there are roads of each of the companies. — *I. V. Netay, D. V. Baranov*
- **deepseek/deepseek-v4.1-flash:** A country has two capitals and several cities, some of which are connected by roads. Some of the roads are toll roads. It is known that every path from the southern capital to the northern capital contains at least ten toll roads. Prove that all toll roads can be distributed among ten companies so that every path from the southern capital to the northern capital contains a road of each company. — *I. V. Netay, D. V. Baranov*
- **google/gemini-2.5-flash:** There are two capitals and several cities in a country, some of which are connected by roads. Among the roads, some are toll roads. It is known that any path from the southern capital to the northern capital has at least ten toll roads. Prove that all toll roads can be distributed among ten companies such that any path from the southern capital to the northern capital contains roads from each of the companies. — *I. V. Netay, D. V. Baranov*
- **google/gemini-3.8-flash:** In a country, there are two capitals and several towns, some of which are connected by roads. Some of the roads are toll roads. It is known that every path from the southern capital to the northern capital contains at least ten toll roads. Prove that all toll roads can be distributed among ten companies so that every path from the southern capital to the northern capital contains roads belonging to each of the companies. — *I. V. Netay, D. V. Baranov*
- **openai/gpt-6-luna:** A country has two capitals and several cities, some of which are connected by roads. Some of the roads are toll roads. It is known that every route from the southern capital to the northern capital contains at least ten toll roads. Prove that all the toll roads can be assigned to ten companies so that every route from the southern capital to the northern capital contains roads belonging to each of the companies. — *I. V. Netay, D. V. Baranov*

## Footnote

**Russian:** Примечание: a^3 + b^3 + c^3 + d^3 = 100^{100}? означает: сумма кубов чисел a, b, c, d равна 100 в сотой степени.

- **anthropic/claude-haiku-5.5:** Note: $a^3 + b^3 + c^3 + d^3 = 100^{100}$? means: the sum of the cubes of the numbers $a$, $b$, $c$, $d$ equals 100 to the power 100.
- **anthropic/claude-sonnet-5.5:** Note: $a^3 + b^3 + c^3 + d^3 = 100^{100}$ means: the sum of the cubes of the numbers $a$, $b$, $c$, $d$ equals 100 to the power 100.
- **deepseek/deepseek-v4.1-flash:** Note: $a^3 + b^3 + c^3 + d^3 = 100^{100}$? means: the sum of the cubes of the numbers $a$, $b$, $c$, $d$ is equal to 100 to the hundredth power.
- **google/gemini-2.5-flash:** Note: $a^3 + b^3 + c^3 + d^3 = 100^{100}$? means: the sum of the cubes of the numbers $a, b, c, d$ is equal to 100 to the power of 100.
- **google/gemini-3.8-flash:** Note: $a^3 + b^3 + c^3 + d^3 = 100^{100}$ means that the sum of the cubes of the numbers $a$, $b$, $c$, $d$ is equal to 100 to the hundredth power.
- **openai/gpt-6-luna:** Note: $a^3 + b^3 + c^3 + d^3 = 100^{100}$ means that the sum of the cubes of the numbers $a$, $b$, $c$, and $d$ is equal to 100 to the 100th power.

## Warnings (own checks against the Russian)

- `anthropic/claude-haiku-5.5`: none
- `anthropic/claude-sonnet-5.5`: none
- `deepseek/deepseek-v4.1-flash`: none
- `google/gemini-2.5-flash`: none
- `google/gemini-3.8-flash`: none
- `openai/gpt-6-luna`: none

## Flags against the official English edition

- `anthropic/claude-haiku-5.5`: none
- `anthropic/claude-sonnet-5.5`: none
- `deepseek/deepseek-v4.1-flash`: none
- `google/gemini-2.5-flash`: none
- `google/gemini-3.8-flash`: none
- `openai/gpt-6-luna`: none
