# API общих расходов

[Swagger UI](https://lemulik.github.io/shared-expenses/)

Запуск опубликованного контейнера:

    docker run --rm -p 127.0.0.1:8000:8000 -v expenses:/data ghcr.io/lemulik/shared-expenses:latest

Тесты:

    python -m unittest -v