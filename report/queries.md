# Что означают запросы Q1–Q43

Номер Q совпадает с номером запроса на графиках и строкой в sql/queries.sql. Одна строка таблицы hits соответствует одному событию. Ниже приведены исходные команды ClickBench. В PostgreSQL вместо hits использованы hits_heap и hits_col.

В Q1–Q43 входят только SELECT. Отдельные операции с одной записью, включая INSERT, разобраны в приложении Д отчёта.

## Q1–Q12. Подсчёты и группировка

### Q1 · Все события

Сколько всего событий в таблице?

```sql
SELECT COUNT(*) FROM hits;
```

### Q2 · Код рекламы

Посчитать события, у которых код рекламной системы (AdvEngineID) не равен нулю.

```sql
SELECT COUNT(*) FROM hits WHERE AdvEngineID <> 0;
```

### Q3 · Три показателя

Вычислить три показателя по всей таблице — сумму кодов рекламных систем, число событий и среднюю ширину экрана.

```sql
SELECT SUM(AdvEngineID), COUNT(*), AVG(ResolutionWidth)
FROM hits;
```

### Q4 · Среднее UserID

Вычислить среднее значение UserID по всем событиям. При проверке этого запроса обнаружили переполнение суммы в ClickHouse.

```sql
SELECT AVG(UserID) FROM hits;
```

### Q5 · Пользователи

Сколько разных пользователей встречается в таблице?

```sql
SELECT COUNT(DISTINCT UserID) FROM hits;
```

### Q6 · Поисковые фразы

Сколько разных поисковых фраз встречается в таблице? Пустая строка тоже учитывается как значение.

```sql
SELECT COUNT(DISTINCT SearchPhrase) FROM hits;
```

### Q7 · Период данных

Найти самую раннюю и самую позднюю даты событий.

```sql
SELECT MIN(EventDate), MAX(EventDate) FROM hits;
```

### Q8 · Реклама

Посчитать события по каждому ненулевому коду рекламной системы. Первыми показать самые частые коды.

```sql
SELECT AdvEngineID, COUNT(*)
FROM hits
WHERE AdvEngineID <> 0
GROUP BY AdvEngineID
ORDER BY COUNT(*) DESC;
```

### Q9 · Аудитория региона

Найти 10 регионов с наибольшим числом разных пользователей.

```sql
SELECT RegionID, COUNT(DISTINCT UserID) AS u
FROM hits
GROUP BY RegionID
ORDER BY u DESC
LIMIT 10;
```

### Q10 · События региона

Найти 10 регионов с наибольшим числом событий. Для каждого также вычислить сумму кодов рекламных систем, среднюю ширину экрана и число разных пользователей.

```sql
SELECT RegionID, SUM(AdvEngineID), COUNT(*) AS c, AVG(ResolutionWidth), COUNT(DISTINCT UserID)
FROM hits
GROUP BY RegionID
ORDER BY c DESC
LIMIT 10;
```

### Q11 · Модели телефонов

Найти 10 моделей телефонов с наибольшим числом разных пользователей. Пустые названия моделей исключаются.

```sql
SELECT MobilePhoneModel, COUNT(DISTINCT UserID) AS u
FROM hits
WHERE MobilePhoneModel <> ''
GROUP BY MobilePhoneModel
ORDER BY u DESC
LIMIT 10;
```

### Q12 · Тип и модель

Найти 10 сочетаний типа и модели телефона с наибольшим числом разных пользователей. Пропустить пустые названия моделей.

```sql
SELECT MobilePhone, MobilePhoneModel, COUNT(DISTINCT UserID) AS u
FROM hits
WHERE MobilePhoneModel <> ''
GROUP BY MobilePhone, MobilePhoneModel
ORDER BY u DESC
LIMIT 10;
```

## Q13–Q24. Пользователи, фразы и адреса страниц

### Q13 · Частота фраз

Найти 10 самых частых непустых поисковых фраз по числу событий.

```sql
SELECT SearchPhrase, COUNT(*) AS c
FROM hits
WHERE SearchPhrase <> ''
GROUP BY SearchPhrase
ORDER BY c DESC
LIMIT 10;
```

### Q14 · Аудитория фраз

Найти 10 непустых поисковых фраз, которые вводило больше всего разных пользователей.

```sql
SELECT SearchPhrase, COUNT(DISTINCT UserID) AS u
FROM hits
WHERE SearchPhrase <> ''
GROUP BY SearchPhrase
ORDER BY u DESC
LIMIT 10;
```

### Q15 · Система и фраза

Найти 10 самых частых сочетаний поисковой системы и непустой фразы.

```sql
SELECT SearchEngineID, SearchPhrase, COUNT(*) AS c
FROM hits
WHERE SearchPhrase <> ''
GROUP BY SearchEngineID, SearchPhrase
ORDER BY c DESC
LIMIT 10;
```

### Q16 · Активность

Найти 10 пользователей с наибольшим числом событий.

```sql
SELECT UserID, COUNT(*)
FROM hits
GROUP BY UserID
ORDER BY COUNT(*) DESC
LIMIT 10;
```

### Q17 · Частые пары

Найти 10 самых частых сочетаний пользователя и поисковой фразы.

```sql
SELECT UserID, SearchPhrase, COUNT(*)
FROM hits
GROUP BY UserID, SearchPhrase
ORDER BY COUNT(*) DESC
LIMIT 10;
```

### Q18 · Любые пары

Посчитать события для каждой пары «пользователь и фраза». Вернуть любые 10 пар без сортировки.

```sql
SELECT UserID, SearchPhrase, COUNT(*)
FROM hits
GROUP BY UserID, SearchPhrase
LIMIT 10;
```

### Q19 · Минута в часе

Найти 10 самых частых сочетаний пользователя, поисковой фразы и номера минуты внутри часа (от 0 до 59).

```sql
SELECT UserID, extract(minute FROM EventTime) AS m, SearchPhrase, COUNT(*)
FROM hits
GROUP BY UserID, m, SearchPhrase
ORDER BY COUNT(*) DESC
LIMIT 10;
```

### Q20 · Поиск по UserID

Найти события одного пользователя и вернуть его UserID. В наших данных такого пользователя нет, поэтому результат пуст.

```sql
SELECT UserID FROM hits WHERE UserID = 435090932899640449;
```

### Q21 · Текст в URL

Сколько событий содержат текст «google» в адресе страницы (URL)?

```sql
SELECT COUNT(*) FROM hits WHERE URL LIKE '%google%';
```

### Q22 · Фразы и URL

Найти 10 самых частых непустых фраз для URL с «google». Для каждой фразы показать число событий и первый по сортировке URL.

```sql
SELECT SearchPhrase, MIN(URL), COUNT(*) AS c
FROM hits
WHERE URL LIKE '%google%'
  AND SearchPhrase <> ''
GROUP BY SearchPhrase
ORDER BY c DESC
LIMIT 10;
```

### Q23 · Заголовок и URL

Отобрать страницы с «Google» в заголовке и без «.google.» в URL. Для 10 самых частых непустых фраз показать число событий и разных пользователей, минимальные по сортировке URL и заголовок.

```sql
SELECT SearchPhrase, MIN(URL), MIN(Title), COUNT(*) AS c, COUNT(DISTINCT UserID)
FROM hits
WHERE Title LIKE '%Google%'
  AND URL NOT LIKE '%.google.%'
  AND SearchPhrase <> ''
GROUP BY SearchPhrase
ORDER BY c DESC
LIMIT 10;
```

### Q24 · Все поля

Найти 10 самых ранних событий с «google» в URL. Вернуть все 105 полей каждого события.

```sql
SELECT *
FROM hits
WHERE URL LIKE '%google%'
ORDER BY EventTime
LIMIT 10;
```

## Q25–Q36. Сортировка и вычисления

### Q25 · По времени

Вывести поисковые фразы из 10 самых ранних событий с непустой фразой. Повторы возможны.

```sql
SELECT SearchPhrase
FROM hits
WHERE SearchPhrase <> ''
ORDER BY EventTime
LIMIT 10;
```

### Q26 · По тексту

Упорядочить непустые фразы по тексту и вывести первые 10. Повторы возможны.

```sql
SELECT SearchPhrase
FROM hits
WHERE SearchPhrase <> ''
ORDER BY SearchPhrase
LIMIT 10;
```

### Q27 · По двум полям

Вывести 10 непустых фраз в порядке времени событий. При равном времени упорядочить их по тексту.

```sql
SELECT SearchPhrase
FROM hits
WHERE SearchPhrase <> ''
ORDER BY EventTime, SearchPhrase
LIMIT 10;
```

### Q28 · Длина URL

Для счётчиков с более чем 100 тыс. событий с непустым URL найти среднюю длину адреса и число событий. Вывести до 25 групп с самой большой средней длиной.

```sql
SELECT CounterID, AVG(length(URL)) AS l, COUNT(*) AS c
FROM hits
WHERE URL <> ''
GROUP BY CounterID
HAVING COUNT(*) > 100000
ORDER BY l DESC
LIMIT 25;
```

### Q29 · Домены

Извлечь домен из адреса источника (Referer). Для доменов с более чем 100 тыс. событий найти число событий, среднюю длину и минимальное значение адреса. Вывести до 25 групп по убыванию средней длины.

```sql
SELECT REGEXP_REPLACE(Referer, '^https?://(?:www\.)?([^/]+)/.*$', '\1') AS k, AVG(length(Referer)) AS l, COUNT(*) AS c, MIN(Referer)
FROM hits
WHERE Referer <> ''
GROUP BY k
HAVING COUNT(*) > 100000
ORDER BY l DESC
LIMIT 25;
```

### Q30 · 90 сумм

Вычислить 90 сумм ширины экрана. Сначала сложить исходные значения, затем повторить расчёт с прибавлением к каждому значению числа от 1 до 89.

```sql
SELECT SUM(ResolutionWidth),
       SUM(ResolutionWidth + 1),
       SUM(ResolutionWidth + 2),
       SUM(ResolutionWidth + 3),
       SUM(ResolutionWidth + 4),
       SUM(ResolutionWidth + 5),
       SUM(ResolutionWidth + 6),
       SUM(ResolutionWidth + 7),
       SUM(ResolutionWidth + 8),
       SUM(ResolutionWidth + 9),
       SUM(ResolutionWidth + 10),
       SUM(ResolutionWidth + 11),
       SUM(ResolutionWidth + 12),
       SUM(ResolutionWidth + 13),
       SUM(ResolutionWidth + 14),
       SUM(ResolutionWidth + 15),
       SUM(ResolutionWidth + 16),
       SUM(ResolutionWidth + 17),
       SUM(ResolutionWidth + 18),
       SUM(ResolutionWidth + 19),
       SUM(ResolutionWidth + 20),
       SUM(ResolutionWidth + 21),
       SUM(ResolutionWidth + 22),
       SUM(ResolutionWidth + 23),
       SUM(ResolutionWidth + 24),
       SUM(ResolutionWidth + 25),
       SUM(ResolutionWidth + 26),
       SUM(ResolutionWidth + 27),
       SUM(ResolutionWidth + 28),
       SUM(ResolutionWidth + 29),
       SUM(ResolutionWidth + 30),
       SUM(ResolutionWidth + 31),
       SUM(ResolutionWidth + 32),
       SUM(ResolutionWidth + 33),
       SUM(ResolutionWidth + 34),
       SUM(ResolutionWidth + 35),
       SUM(ResolutionWidth + 36),
       SUM(ResolutionWidth + 37),
       SUM(ResolutionWidth + 38),
       SUM(ResolutionWidth + 39),
       SUM(ResolutionWidth + 40),
       SUM(ResolutionWidth + 41),
       SUM(ResolutionWidth + 42),
       SUM(ResolutionWidth + 43),
       SUM(ResolutionWidth + 44),
       SUM(ResolutionWidth + 45),
       SUM(ResolutionWidth + 46),
       SUM(ResolutionWidth + 47),
       SUM(ResolutionWidth + 48),
       SUM(ResolutionWidth + 49),
       SUM(ResolutionWidth + 50),
       SUM(ResolutionWidth + 51),
       SUM(ResolutionWidth + 52),
       SUM(ResolutionWidth + 53),
       SUM(ResolutionWidth + 54),
       SUM(ResolutionWidth + 55),
       SUM(ResolutionWidth + 56),
       SUM(ResolutionWidth + 57),
       SUM(ResolutionWidth + 58),
       SUM(ResolutionWidth + 59),
       SUM(ResolutionWidth + 60),
       SUM(ResolutionWidth + 61),
       SUM(ResolutionWidth + 62),
       SUM(ResolutionWidth + 63),
       SUM(ResolutionWidth + 64),
       SUM(ResolutionWidth + 65),
       SUM(ResolutionWidth + 66),
       SUM(ResolutionWidth + 67),
       SUM(ResolutionWidth + 68),
       SUM(ResolutionWidth + 69),
       SUM(ResolutionWidth + 70),
       SUM(ResolutionWidth + 71),
       SUM(ResolutionWidth + 72),
       SUM(ResolutionWidth + 73),
       SUM(ResolutionWidth + 74),
       SUM(ResolutionWidth + 75),
       SUM(ResolutionWidth + 76),
       SUM(ResolutionWidth + 77),
       SUM(ResolutionWidth + 78),
       SUM(ResolutionWidth + 79),
       SUM(ResolutionWidth + 80),
       SUM(ResolutionWidth + 81),
       SUM(ResolutionWidth + 82),
       SUM(ResolutionWidth + 83),
       SUM(ResolutionWidth + 84),
       SUM(ResolutionWidth + 85),
       SUM(ResolutionWidth + 86),
       SUM(ResolutionWidth + 87),
       SUM(ResolutionWidth + 88),
       SUM(ResolutionWidth + 89)
FROM hits;
```

### Q31 · Система и IP

Для событий с непустой фразой найти 10 самых частых сочетаний поисковой системы и IP-адреса. В каждой группе посчитать события, обновления страницы и среднюю ширину экрана.

```sql
SELECT SearchEngineID, ClientIP, COUNT(*) AS c, SUM(IsRefresh), AVG(ResolutionWidth)
FROM hits
WHERE SearchPhrase <> ''
GROUP BY SearchEngineID, ClientIP
ORDER BY c DESC
LIMIT 10;
```

### Q32 · Событие и IP

Для событий с непустой фразой выбрать 10 самых частых пар из номера события и IP-адреса. Для каждой посчитать события, обновления страницы и среднюю ширину экрана.

```sql
SELECT WatchID, ClientIP, COUNT(*) AS c, SUM(IsRefresh), AVG(ResolutionWidth)
FROM hits
WHERE SearchPhrase <> ''
GROUP BY WatchID, ClientIP
ORDER BY c DESC
LIMIT 10;
```

### Q33 · Без фильтра

Повторить Q32 на всех событиях, включая события с пустой поисковой фразой.

```sql
SELECT WatchID, ClientIP, COUNT(*) AS c, SUM(IsRefresh), AVG(ResolutionWidth)
FROM hits
GROUP BY WatchID, ClientIP
ORDER BY c DESC
LIMIT 10;
```

### Q34 · Частые URL

Найти 10 адресов страниц, для которых в таблице больше всего событий.

```sql
SELECT URL, COUNT(*) AS c
FROM hits
GROUP BY URL
ORDER BY c DESC
LIMIT 10;
```

### Q35 · Константа

Как в Q34, найти 10 самых частых URL, добавив в результат постоянное значение 1.

```sql
SELECT 1, URL, COUNT(*) AS c
FROM hits
GROUP BY 1, URL
ORDER BY c DESC
LIMIT 10;
```

### Q36 · Вычисления с IP

Найти 10 самых частых IP-адресов. В группировку вместе с числовым значением IP включить ещё три числа, вычитая из него 1, 2 и 3.

```sql
SELECT ClientIP, ClientIP - 1, ClientIP - 2, ClientIP - 3, COUNT(*) AS c
FROM hits
GROUP BY ClientIP, ClientIP - 1, ClientIP - 2, ClientIP - 3
ORDER BY c DESC
LIMIT 10;
```

## Q37–Q43. Просмотры по счётчику 62

Все семь запросов выбирают счётчик 62 и исключают обновления страницы. Q37–Q42 охватывают июль 2013 года, Q43 — только 14 и 15 июля. В Q37, Q38, Q42 и Q43 учитываются только события с DontCountHits = 0.

### Q37 · Адреса страниц

Найти 10 адресов страниц с наибольшим числом просмотров. Исключить пустые адреса и события с признаком «не учитывать просмотр».

```sql
SELECT URL, COUNT(*) AS PageViews
FROM hits
WHERE CounterID = 62
  AND EventDate >= '2013-07-01'
  AND EventDate <= '2013-07-31'
  AND DontCountHits = 0
  AND IsRefresh = 0
  AND URL <> ''
GROUP BY URL
ORDER BY PageViews DESC
LIMIT 10;
```

### Q38 · Заголовки

Найти 10 самых просматриваемых заголовков страниц. Исключить пустые заголовки и события с признаком «не учитывать просмотр».

```sql
SELECT Title, COUNT(*) AS PageViews
FROM hits
WHERE CounterID = 62
  AND EventDate >= '2013-07-01'
  AND EventDate <= '2013-07-31'
  AND DontCountHits = 0
  AND IsRefresh = 0
  AND Title <> ''
GROUP BY Title
ORDER BY PageViews DESC
LIMIT 10;
```

### Q39 · Переходы

Подсчитать переходы по ссылкам для каждого URL, исключая скачивания. Отсортировать по числу переходов, пропустить первые 1 000 адресов и взять до 10 следующих.

```sql
SELECT URL, COUNT(*) AS PageViews
FROM hits
WHERE CounterID = 62
  AND EventDate >= '2013-07-01'
  AND EventDate <= '2013-07-31'
  AND IsRefresh = 0
  AND IsLink <> 0
  AND IsDownload = 0
GROUP BY URL
ORDER BY PageViews DESC
LIMIT 10 OFFSET 1000;
```

### Q40 · Источники

Подсчитать просмотры по источнику трафика, поисковой и рекламной системам и адресу назначения. Если оба кода систем нулевые, учесть и адрес источника. Пропустить 1 000 самых частых групп и взять до 10 следующих.

```sql
SELECT TraficSourceID, SearchEngineID, AdvEngineID, CASE WHEN (SearchEngineID = 0
  AND AdvEngineID = 0) THEN Referer ELSE '' END AS Src, URL AS Dst, COUNT(*) AS PageViews
FROM hits
WHERE CounterID = 62
  AND EventDate >= '2013-07-01'
  AND EventDate <= '2013-07-31'
  AND IsRefresh = 0
GROUP BY TraficSourceID, SearchEngineID, AdvEngineID, Src, Dst
ORDER BY PageViews DESC
LIMIT 10 OFFSET 1000;
```

### Q41 · Хеш URL и дата

Оставить события с кодом источника −1 или 6 и заданным хешем адреса источника. Подсчитать просмотры по хешу URL и дате. Пропустить 100 самых частых групп и взять до 10 следующих.

```sql
SELECT URLHash, EventDate, COUNT(*) AS PageViews
FROM hits
WHERE CounterID = 62
  AND EventDate >= '2013-07-01'
  AND EventDate <= '2013-07-31'
  AND IsRefresh = 0
  AND TraficSourceID IN (-1, 6)
  AND RefererHash = 3594120000172545465
GROUP BY URLHash, EventDate
ORDER BY PageViews DESC
LIMIT 10 OFFSET 100;
```

### Q42 · Размер окна

Для заданного хеша URL подсчитать просмотры по ширине и высоте окна браузера. Пропустить 10 000 самых частых групп и взять до 10 следующих. В нашем наборе результат пуст.

```sql
SELECT WindowClientWidth, WindowClientHeight, COUNT(*) AS PageViews
FROM hits
WHERE CounterID = 62
  AND EventDate >= '2013-07-01'
  AND EventDate <= '2013-07-31'
  AND IsRefresh = 0
  AND DontCountHits = 0
  AND URLHash = 2868770270353813622
GROUP BY WindowClientWidth, WindowClientHeight
ORDER BY PageViews DESC
LIMIT 10 OFFSET 10000;
```

### Q43 · По минутам

Посчитать просмотры по минутам за 14 и 15 июля. Расположить минуты в порядке времени, пропустить первые 1 000 групп и вывести до 10 следующих.

```sql
SELECT DATE_TRUNC('minute', EventTime) AS M, COUNT(*) AS PageViews
FROM hits
WHERE CounterID = 62
  AND EventDate >= '2013-07-14'
  AND EventDate <= '2013-07-15'
  AND IsRefresh = 0
  AND DontCountHits = 0
GROUP BY DATE_TRUNC('minute', EventTime)
ORDER BY DATE_TRUNC('minute', EventTime)
LIMIT 10 OFFSET 1000;
```
