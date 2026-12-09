# Model comparison: 31-fall-basic-senior

Prompt v2, same input for every model. Projection assumes the 256 in-scope Russian sets cost about the same each (advanced sets are longer, so treat it as a lower bound).

**Official English edition (disclosed control, used for checking only):** https://www.math.toronto.edu/oz/turgor/archives/TT2009F_SOproblems.pdf, University of Toronto Tournament of Towns archive, courtesy of Andy Liu. It is a free adaptation, so 'vs official' compares facts (problem count, points, numbers), not wording.

| Model | Cost | Tokens in / out | Seconds | Own checks | vs official | Whole archive (est.) |
|---|---|---|---|---|---|---|
| `anthropic/claude-haiku-5.5` | $0.0015 | 1913 / 2531 | 10.36 | pass | match | $0.37 |
| `deepseek/deepseek-v4.1-flash` | $0.0025 | 1430 / 8000 | 53.05 | 1 warning(s) | match | $0.64 |
| `google/gemini-2.5-flash` | $0.0021 | 1434 / 655 | 3.06 | pass | match | $0.53 |
| `openai/gpt-6-luna` | $0.0008 | 1358 / 1243 | 18.62 | pass | match | $0.20 |

## Problem 1 (4 points)

**Russian:** Семизначный код, состоящий из семи различных цифр, назовем хорошим. Паролем сейфа является хороший код. Известно, что сейф откроется, если введен хороший код и на каком-нибудь месте цифра кода совпала с соответствующей цифрой пароля. Можно ли гарантированно открыть сейф быстрее чем за 7 попыток?

**Official English (control):** A 7-digit passcode is called good if all digits are different. A safe has a good passcode, and it opens if seven digits are entered and one of the digits matches the corresponding digit of the passcode. Is there a method of opening the safe box with an unknown passcode using less than 7 attempts?

- **anthropic/claude-haiku-5.5:** A seven-digit code consisting of seven different digits is called good. The password of a safe is a good code. It is known that the safe will open if a good code is entered and, in some position, the digit of the code coincides with the digit of the password in that same position. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*
- **deepseek/deepseek-v4.1-flash:** (missing) — **
- **google/gemini-2.5-flash:** A seven-digit code consisting of seven distinct digits is called good. The safe's password is a good code. It is known that the safe will open if a good code is entered and a digit in some position of the entered code matches the corresponding digit of the password. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*
- **openai/gpt-6-luna:** A 7-digit code consisting of 7 different digits is called good. The safe's password is a good code. It is known that the safe will open if a good code is entered and, in at least one position, its digit matches the corresponding digit of the password. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*

## Problem 2 (4 points)

**Russian:** В пространстве расположена замкнутая шестизвенная ломаная ABCDEF, противоположные звенья которой параллельны (AB || DE, BC || EF и CD || FA). При этом AB не равно DE. Докажите, что все звенья ломаной лежат в одной плоскости.

**Official English (control):** A, B, C, D, E and F are points in space such that AB is parallel to DE, BC is parallel to EF , CD is parallel to F A, but AB ⁄= DE. Prove that all six points lie in the same plane.

- **anthropic/claude-haiku-5.5:** In space there is a closed six-link polygonal line $ABCDEF$, whose opposite links are parallel ($AB \parallel DE$, $BC \parallel EF$ and $CD \parallel FA$). Here $AB \ne DE$. Prove that all the links of the polygonal line lie in one plane. — *V. V. Proizvolov*
- **deepseek/deepseek-v4.1-flash:** (missing) — **
- **google/gemini-2.5-flash:** A closed polygonal line $ABCDEF$ with six segments is located in space, such that opposite segments are parallel ($AB \parallel DE$, $BC \parallel EF$ and $CD \parallel FA$). Also, $AB \ne DE$. Prove that all segments of the polygonal line lie in a single plane. — *V. V. Proizvolov*
- **openai/gpt-6-luna:** A closed polygonal line $ABCDEF$ with 6 segments lies in space, and its opposite segments are parallel ($AB \parallel DE$, $BC \parallel EF$ and $CD \parallel FA$). Also, $AB \ne DE$. Prove that all the segments of the polygonal line lie in one plane. — *V. V. Proizvolov*

## Problem 3 (4 points)

**Russian:** Существуют ли такие натуральные числа a, b, c, d, что a^3 + b^3 + c^3 + d^3 = 100^{100}?

**Official English (control):** Are there positive integers a, b, c and d such that a3 + b3 + c3 + d3 = 100100?

- **anthropic/claude-haiku-5.5:** Do there exist positive integers $a$, $b$, $c$, $d$ such that $a^3 + b^3 + c^3 + d^3 = 100^{100}$? — *M. V. Murashkin*
- **deepseek/deepseek-v4.1-flash:** (missing) — **
- **google/gemini-2.5-flash:** Do there exist positive integers $a, b, c, d$ such that $a^3 + b^3 + c^3 + d^3 = 100^{100}$? — *M. V. Murashkin*
- **openai/gpt-6-luna:** Do there exist positive integers $a$, $b$, $c$ and $d$ such that $a^3 + b^3 + c^3 + d^3 = 100^{100}$? — *M. V. Murashkin*

## Problem 4 (4 points)

**Russian:** На сторонах правильного 2009-угольника отметили по точке. Эти точки являются вершинами 2009-угольника площади S. Каждую из отмеченных точек отразили относительно середины стороны, на которой эта точка лежит. Докажите, что 2009-угольник с вершинами в отраженных точках также имеет площадь S.

**Official English (control):** A point is chosen on each side of a regular 2009-gon. Let S be the area of the 2009-gon with vertices at these points. For each of the chosen points, reflect it across the midpoint of its side. Prove that the 2009-gon with vertices at the images of these reflections also has area S.

- **anthropic/claude-haiku-5.5:** On the sides of a regular 2009-gon, one point has been marked on each side. These points are the vertices of a 2009-gon of area $S$. Each of the marked points has been reflected in the midpoint of the side on which it lies. Prove that the 2009-gon with vertices at the reflected points also has area $S$. — *P. A. Kozhevnikov*
- **deepseek/deepseek-v4.1-flash:** (missing) — **
- **google/gemini-2.5-flash:** A point is marked on each side of a regular 2009-gon. These points are the vertices of a 2009-gon with area $S$. Each of the marked points is reflected with respect to the midpoint of the side on which it lies. Prove that the 2009-gon with vertices at the reflected points also has area $S$. — *P. A. Kozhevnikov*
- **openai/gpt-6-luna:** A point is marked on each side of a regular 2009-gon. These points are the vertices of a 2009-gon of area $S$. Each marked point is reflected about the midpoint of the side on which it lies. Prove that the 2009-gon whose vertices are the reflected points also has area $S$. — *P. A. Kozhevnikov*

## Problem 5 (5 points)

**Russian:** В стране две столицы и несколько городов, некоторые из них соединены дорогами. Среди дорог есть платные. Известно, что на любом пути из южной столицы в северную имеется не меньше десяти платных дорог. Докажите, что все платные дороги можно раздать десяти компаниям так, чтобы на любом пути из южной столицы в северную имелись дороги каждой из компаний.

**Official English (control):** A country has two capitals and several towns. Some of them are connected by roads. Some of the roads are toll roads where a fee is charged for driving along them. It is known that any route from the south capital to the north capital contains at least ten toll roads. Prove that all toll roads can be distributed among ten companies so that anybody driving from the south capital to the north capital must pay each of these companies.

- **anthropic/claude-haiku-5.5:** In a country there are two capitals and several cities, some of which are connected by roads. Some of the roads are toll roads. It is known that on any path from the southern capital to the northern capital there are at least ten toll roads. Prove that all the toll roads can be distributed among ten companies so that on any path from the southern capital to the northern capital there are roads of each of the companies. — *I. V. Netay, D. V. Baranov*
- **deepseek/deepseek-v4.1-flash:** (missing) — **
- **google/gemini-2.5-flash:** There are two capitals and several cities in a country, some of which are connected by roads. Among the roads, some are toll roads. It is known that any path from the southern capital to the northern capital contains at least ten toll roads. Prove that all toll roads can be distributed among ten companies such that any path from the southern capital to the northern capital contains roads from each of the companies. — *I. V. Netay, D. V. Baranov*
- **openai/gpt-6-luna:** A country has 2 capitals and several cities, some of which are connected by roads. Some of the roads are toll roads. It is known that every route from the southern capital to the northern capital contains at least 10 toll roads. Prove that all the toll roads can be assigned to 10 companies so that every route from the southern capital to the northern capital contains roads belonging to each of the companies. — *I. V. Netay, D. V. Baranov*

## Footnote

**Russian:** Примечание: a^3 + b^3 + c^3 + d^3 = 100^{100}? означает: сумма кубов чисел a, b, c, d равна 100 в сотой степени.

- **anthropic/claude-haiku-5.5:** Note: $a^3 + b^3 + c^3 + d^3 = 100^{100}?$ means that the sum of the cubes of the numbers $a$, $b$, $c$, $d$ is equal to 100 to the power of 100.
- **deepseek/deepseek-v4.1-flash:** (missing)
- **google/gemini-2.5-flash:** Note: $a^3 + b^3 + c^3 + d^3 = 100^{100}$? means: the sum of the cubes of the numbers $a, b, c, d$ is equal to 100 to the power of 100.
- **openai/gpt-6-luna:** Note: Does $a^3 + b^3 + c^3 + d^3 = 100^{100}$ mean that the sum of the cubes of the numbers $a$, $b$, $c$ and $d$ equals 100 to the power 100?

## Warnings (own checks against the Russian)

- `anthropic/claude-haiku-5.5`: none
- `deepseek/deepseek-v4.1-flash`: could not read the reply as JSON: the model returned no text (it may have used its whole token allowance on reasoning)
- `google/gemini-2.5-flash`: none
- `openai/gpt-6-luna`: none

## Flags against the official English edition

- `anthropic/claude-haiku-5.5`: none
- `deepseek/deepseek-v4.1-flash`: none
- `google/gemini-2.5-flash`: none
- `openai/gpt-6-luna`: none
