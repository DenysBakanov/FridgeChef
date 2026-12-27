# Актуальна документація проєкту FridgeChef

У цій теці зібрано повний актуальний комплект документації станом на **27.12.2026** (оригінали в корені проєкту збережені без змін).

## Склад комплекту
1. **SRS FridgeChef_v2.docx** — Повна специфікація вимог (Software Requirements Specification v2.0):
   - Узгоджені функціональні (FR-01–FR-11) та нефункціональні вимоги, Use Cases (UC-01–UC-07 із edge cases), класи/об’єкти (3.4), дизайн-обмеження, логічна модель БД PostgreSQL 19, Change Management Process (розділ 5) та Traceability Matrix (Appendix A).
   - Уточнено UI-частину (підтримка `favicon.svg`, перемикача світлої/темної теми Light/Dark, Planned Recipes, приготування зі списанням і підтвердженням простроченого, масове видалення простроченого, агрегований список покупок, Select All і Share без посилань).
   - Схема БД оновлена до **14 таблиць** (додано `planned_recipes`), **10 роутерів FastAPI**, **5/5 тестів pytest**.
   - Включено 7 діаграм (Sequence, DFD Level 0/1, STD, ERD).
2. **Product Backlog FridgeChef_v2.xlsx** — Беклог продукту (18 User Stories, 79 SP, Epics, статус `Done`, детальні Sunny Day + Edge Cases у `How to demo / Notes`, 6 учасників команди).
3. **Sprint backlog FridgeChef 1_v2.xlsx** — Беклог спринтів:
   - Аркуш `Sprint` (Sprint 1: 36 задач, 120 год, оцінки по 6 учасниках, подвійний Burndown Chart `Plan vs Actual`).
   - Аркуш `Sprint 2 (Demo Core)` (US #6 та US #7 + підготовка демо: 16 задач, 60 год, Burndown Chart).
4. **FridgeChef_Pitch_Presentation.pptx** — Фінальна презентація українською мовою (12 слайдів 16:9 + нотатки спікера).
5. **FridgeChef_Demo_Scenario_and_Roles.docx** — Посібник спікера: текст 90-секундного elevator pitch, розподіл ролей (6 учасників), 5-актний сценарій живого демо, чек-лист запуску та План Б.
6. **diagrams/** — Окремі PNG-файли всіх 7 інженерних діаграм (`fig1`–`fig7`).

## Команда (6 учасників)
- **Денис Баканов** (ПЗПІ-24-7) — Scrum Master, UI/UX Designer, Front-end Developer (`denys.bakanov@nure.ua`)
- **Владислав Коломієць** (ПЗПІ-24-7) — Back-end Developer, Database Architect (`vladyslav.kolomiiets1@nure.ua`)
- **Артем Ришковець** (ПЗПІ-24-7) — Full-Stack Developer, Mobile Lead (`artem.ryshkovets@nure.ua`)
- **Герман Васильєв** (ПЗПІ-24-2) — Business Analyst, QA Engineer (`herman.vasyliev@nure.ua`)
- **Микола Рянський** (Рянський Микола Миколайович, ПЗПІ-24-7) — Full-Stack Developer (`mykola.rianskyi@nure.ua`)
- **Софія Скобенко** (ПЗПІ-24-7) — Product Owner, QA Engineer (`—`, поки без пошти)
