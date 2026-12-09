# Model comparison: 31-fall-basic-junior

Prompt v2, same input for every model. Projection assumes the 256 in-scope Russian sets cost about the same each (advanced sets are longer, so treat it as a lower bound).

**Official English edition (disclosed control, used for checking only):** https://www.math.toronto.edu/oz/turgor/archives/TT2009F_JOproblems.pdf, University of Toronto Tournament of Towns archive, courtesy of Andy Liu. It is a free adaptation, so 'vs official' compares facts (problem count, points, numbers), not wording.

| Model | Cost | Tokens in / out | Seconds | Own checks | vs official | Whole archive (est.) |
|---|---|---|---|---|---|---|
| `anthropic/claude-haiku-5.5` | $0.0015 | 1972 / 2684 | 10.79 | pass | match | $0.39 |
| `deepseek/deepseek-v4.1-flash` | $0.0035 | 1459 / 4990 | 33.41 | pass | match | $0.90 |
| `google/gemini-2.5-flash` | $0.0020 | 1438 / 627 | 3.17 | pass | match | $0.51 |
| `openai/gpt-6-luna` | $0.0009 | 1368 / 1378 | 13.53 | pass | match | $0.22 |

## Problem 1 (3 points)

**Russian:** Можно ли квадрат разрезать на 9 квадратов и раскрасить их так, чтобы получились 1 белый, 3 серых и 5 черных квадратов, причем одноцветные квадраты были бы равны, а разноцветные квадраты --- не равны?

**Official English (control):** Is it possible to cut a square into nine squares and colour one of them white, three of them grey and five of them black, such that squares of the same colour have the same size and squares of different colours will have different sizes?

- **anthropic/claude-haiku-5.5:** Is it possible to cut a square into 9 squares and colour them so that there are 1 white, 3 grey and 5 black squares, where squares of the same colour are equal and squares of different colours are not equal? — *N. I. Avilov*
- **deepseek/deepseek-v4.1-flash:** Is it possible to cut a square into 9 squares and colour them so that there are 1 white, 3 grey and 5 black squares, with all squares of the same colour equal and squares of different colours not equal? — *N. I. Avilov*
- **google/gemini-2.5-flash:** Is it possible to cut a square into 9 squares and colour them such that there is 1 white, 3 grey and 5 black squares, with squares of the same colour being equal in size, and squares of different colours being unequal? — *N. I. Avilov*
- **openai/gpt-6-luna:** Is it possible to cut a square into 9 squares and colour them so that there are 1 white, 3 grey and 5 black squares, with squares of the same colour being equal and squares of different colours being unequal? — *N. I. Avilov*

## Problem 2 (4 points)

**Russian:** Есть 40 гирек массой 1 г, 2 г, ... , 40 г. Из них выбрали 10 гирь четной массы и положили на левую чашу весов. Затем выбрали 10 гирь нечетной массы и положили на правую чашу весов. Весы оказались в равновесии. Докажите, что на какой-нибудь чаше есть две гири с разностью масс в 20 г.

**Official English (control):** There are forty weights: 1, 2, . . . , 40 grams. Ten weights with even masses were put on the left pan of a balance. Ten weights with odd masses were put on the right pan of the balance. The left and the right pans are balanced. Prove that one pan contains two weights whose masses differ by exactly 20 grams.

- **anthropic/claude-haiku-5.5:** There are 40 weights with masses 1 g, 2 g, ..., 40 g. From them, 10 weights of even mass were chosen and placed on the left pan of a balance. Then 10 weights of odd mass were chosen and placed on the right pan. The balance was in equilibrium. Prove that on one of the pans there are two weights whose masses differ by 20 g. — *V. V. Proizvolov*
- **deepseek/deepseek-v4.1-flash:** There are 40 weights of masses 1 g, 2 g, ..., 40 g. From them, 10 weights of even mass were chosen and placed on the left pan of a balance. Then 10 weights of odd mass were chosen and placed on the right pan. The balance was in equilibrium. Prove that on some pan there are two weights whose masses differ by 20 g. — *V. V. Proizvolov*
- **google/gemini-2.5-flash:** There are 40 weights with masses 1 g, 2 g, ..., 40 g. From these, 10 weights of even mass are chosen and placed on the left pan of a balance. Then 10 weights of odd mass are chosen and placed on the right pan of the balance. The balance is in equilibrium. Prove that on one of the pans there are two weights with a mass difference of 20 g. — *V. V. Proizvolov*
- **openai/gpt-6-luna:** There are 40 weights with masses 1 g, 2 g, ... , 40 g. 10 weights of even mass were chosen and placed on the left pan of a balance. Then 10 weights of odd mass were chosen and placed on the right pan. The balance was in equilibrium. Prove that on at least one pan there are 2 weights whose masses differ by 20 g. — *V. V. Proizvolov*

## Problem 3 (4 points)

**Russian:** На столе лежит картонный круг радиуса 5 см. Петя, пока возможно, прикладывает к кругу снаружи картонные квадраты со стороной 5 см так, чтобы выполнялись условия:
1) у каждого квадрата одна вершина лежит на границе круга;
2) квадраты не перекрываются;
3) каждый следующий квадрат касается предыдущего вершиной к вершине. Определите, сколько квадратов может выложить Петя, и докажите, что последний и первый квадрат тоже коснутся вершинами.

**Official English (control):** A cardboard circular disk of radius 5 centimetres is placed on the table. While it is possible, Peter puts cardboard squares with side 5 centimetres outside the disk so that: (1) one vertex of each square lies on the boundary of the disk; (2) the squares do not overlap; (3) each square has a common vertex with the preceding one. Find how many squares Peter can put on the table, and prove that the first and the last of them must also have a common vertex.

- **anthropic/claude-haiku-5.5:** A cardboard disc of radius 5 cm lies on a table. Petya, for as long as it is possible, places cardboard squares with side 5 cm against the disc from the outside, so that the following conditions hold:
1) each square has one vertex lying on the boundary of the disc;
2) the squares do not overlap;
3) each next square touches the previous one vertex to vertex.
Determine how many squares Petya can lay out, and prove that the last square and the first square also touch vertex to vertex. — *A. V. Shapovalov*
- **deepseek/deepseek-v4.1-flash:** On a table lies a cardboard circle of radius 5 cm. Petya, while possible, places cardboard squares of side 5 cm against the circle from outside so that the following conditions are satisfied:
1) each square has one vertex on the boundary of the circle;
2) the squares do not overlap;
3) each next square touches the previous one vertex to vertex.
Determine how many squares Petya can lay out, and prove that the last and first squares will also touch at vertices. — *A. V. Shapovalov*
- **google/gemini-2.5-flash:** A cardboard circle of radius 5 cm lies on a table. Petya, as long as possible, places cardboard squares with side length 5 cm next to the circle from the outside, such that the following conditions are met:
1) one vertex of each square lies on the boundary of the circle;
2) the squares do not overlap;
3) each subsequent square touches the previous one vertex-to-vertex. Determine how many squares Petya can place, and prove that the last and first squares will also touch vertex-to-vertex. — *A. V. Shapovalov*
- **openai/gpt-6-luna:** A cardboard disc of radius 5 cm is lying on a table. Petya places cardboard squares of side 5 cm around the outside of the disc, as long as possible, so that the following conditions hold:
1) one vertex of each square lies on the boundary of the disc;
2) the squares do not overlap;
3) each square after the first touches the previous square vertex to vertex. Determine how many squares Petya can place, and prove that the last and first squares will also touch at their vertices. — *A. V. Shapovalov*

## Problem 4 (5 points)

**Russian:** Семизначный код, состоящий из семи различных цифр, назовем хорошим. Паролем сейфа является хороший код. Известно, что сейф откроется, если введен хороший код и на каком-нибудь месте цифра кода совпала с соответствующей цифрой пароля. Можно ли гарантированно открыть сейф быстрее чем за 7 попыток?

**Official English (control):** We only know that the password of a safe consists of 7 different digits. The safe will open if we enter 7 different digits, and one of them matches the corresponding digit of the password. Can we open this safe in less than 7 attempts?

- **anthropic/claude-haiku-5.5:** A seven-digit code consisting of seven different digits is called good. The password of a safe is a good code. It is known that the safe will open if a good code is entered and, in some position, the digit of the code coincides with the corresponding digit of the password. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*
- **deepseek/deepseek-v4.1-flash:** We shall call a seven-digit code consisting of seven distinct digits good. The password of a safe is a good code. It is known that the safe will open if a good code is entered and in some position the digit of the code coincides with the corresponding digit of the password. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*
- **google/gemini-2.5-flash:** A seven-digit code consisting of seven distinct digits is called good. The safe's password is a good code. It is known that the safe will open if a good code is entered and at some position a digit of the entered code matches the corresponding digit of the password. Is it possible to guarantee opening the safe in fewer than 7 attempts? — *D. V. Baranov*
- **openai/gpt-6-luna:** A 7-digit code consisting of 7 distinct digits is called good. The safe's password is a good code. It is known that the safe will open if a good code is entered and, in at least one position, its digit matches the corresponding digit of the password. Is it possible to guarantee that the safe can be opened in fewer than 7 attempts? — *D. V. Baranov*

## Problem 5 (5 points)

**Russian:** На новом сайте зарегистрировалось 2000 человек. Каждый пригласил к себе в друзья по 1000 человек. Два человека объявляются друзьями тогда и только тогда, когда каждый из них пригласил другого в друзья. Какое наименьшее количество пар друзей могло образоваться?

**Official English (control):** A new website registered 2000 people. Each of them invited 1000 other registered people to be their friends. Two people are considered to be friends if and only if they have invited each other. What is the minimum number of pairs of friends on this website?

- **anthropic/claude-haiku-5.5:** On a new website, 2000 people have registered. Each of them invited 1000 people to be their friends. Two people are declared friends if and only if each of them invited the other to be a friend. What is the smallest number of pairs of friends that could have formed? — *A. Yu. Evnin*
- **deepseek/deepseek-v4.1-flash:** 2000 people registered on a new website. Each invited 1000 people to be their friends. Two people are declared friends if and only if each of them invited the other to be friends. What is the smallest number of pairs of friends that could have formed? — *A. Yu. Evnin*
- **google/gemini-2.5-flash:** 2000 people registered on a new website. Each person invited 1000 people to be their friends. Two people are declared friends if and only if each of them invited the other to be friends. What is the minimum number of pairs of friends that could have formed? — *A. Yu. Evnin*
- **openai/gpt-6-luna:** 2000 people registered on a new website. Each invited 1000 people to be their friends. Two people are declared friends if and only if each invited the other to be their friend. What is the smallest number of pairs of friends that could have formed? — *A. Yu. Evnin*

## Warnings (own checks against the Russian)

- `anthropic/claude-haiku-5.5`: none
- `deepseek/deepseek-v4.1-flash`: none
- `google/gemini-2.5-flash`: none
- `openai/gpt-6-luna`: none

## Flags against the official English edition

- `anthropic/claude-haiku-5.5`: none
- `deepseek/deepseek-v4.1-flash`: none
- `google/gemini-2.5-flash`: none
- `openai/gpt-6-luna`: none
