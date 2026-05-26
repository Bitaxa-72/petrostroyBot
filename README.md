# petrostroyBot

Backend API and WordPress chatbot plugin for the Soyuzpetrostroy website.

## Structure

- `backend/` - FastAPI bot service, parser, Docker Compose files.
- `pluginwp/` - WordPress chatbot plugin.

## Runtime Notes

Do not commit `.env` files or server backups. Site data is generated with:

```bash
cd backend
python -m app.services.parser
```

The generated `backend/app/services/organization_data.json` is intentionally ignored.
