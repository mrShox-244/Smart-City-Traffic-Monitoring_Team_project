# RAG и база знаний (`feature/rag`)

## Как устроено
1. Документация проекта и шпаргалки лежат в `rag_docs/*.md`.
2. `agent.py` читает файлы из `rag_docs/`, режет их на чанки и сохраняет индекс.
3. При поиске возвращаются наиболее релевантные фрагменты с указанием файла-источника.

## Запуск и проверка
Set-Content -Encoding UTF8 rag_docs/README_rag.md "# RAG и база знаний (feature/rag)`n`nФайлы документации лежат в rag_docs/*.md. Пересборка: python agent.py --rebuild. Поиск: python agent.py --query `"topic run_id sequence`""
@'
# Словарь данных группы 5
- topic, run_id, sequence (уникальный ключ дедупликации)
- device_id, timestamp, остальные поля сверить с таблицей группы 5
