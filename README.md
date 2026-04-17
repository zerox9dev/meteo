# meteop

Сканер value bets на погодных рынках [Polymarket](https://polymarket.com/weather).

Сравнивает рыночные цены с ансамблевым прогнозом погоды (GFS, 30 членов) и находит диапазоны температуры, где рынок недооценивает вероятность.

## Как работает

1. Подтягивает все активные температурные события с Polymarket Gamma API
2. Для каждого города и даты запрашивает ансамблевый прогноз с [Open-Meteo](https://open-meteo.com/) (бесплатно, без ключа)
3. Считает долю членов ансамбля, попавших в каждый диапазон — это и есть вероятность прогноза
4. Выводит диапазоны, где `forecast_prob − market_price ≥ 5%`

## Запуск

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Структура

```
main.py          — точка входа
src/
  config.py      — координаты городов, порог edge
  polymarket.py  — Polymarket Gamma API
  weather.py     — Open-Meteo Ensemble API
  analyzer.py    — логика: парсинг, расчёт edge, вывод
```

## Добавить город

В [`src/config.py`](src/config.py) добавь запись в `CITY_COORDS`:

```python
"название": (lat, lon, "celsius"),  # ICAO станция
```

Координаты берутся из `resolutionSource` рынка (ссылка на Weather Underground).

---

> Не является финансовым советом.
