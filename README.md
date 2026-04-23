# ByteAcademy Deployment

This project is now prepared for GitHub + Vercel deployment.

## Before Deploying

1. Create a GitHub repository and push this project from `C:\Users\rc\OneDrive\Documents\ByteAcedemy\myproject`.
2. In Vercel, import that GitHub repository.
3. Add a Vercel Postgres database from the Storage tab so `DATABASE_URL` is created automatically.
4. Add these environment variables in Vercel:
   - `DJANGO_SECRET_KEY`
   - `DJANGO_DEBUG=False`
   - `DJANGO_ALLOWED_HOSTS=.vercel.app`
   - `DJANGO_CSRF_TRUSTED_ORIGINS=https://*.vercel.app`
   - Your email/payment keys if you want those features live

## Important Notes

- `manage.py` is auto-detected by Vercel's Django support.
- `build.py` runs `collectstatic` and `migrate` during each deploy.
- Do not commit `.env`, SQLite databases, or uploaded media files.
- If you deploy without Postgres, pages may open but registration, contact forms, password reset, and purchases will not persist correctly on Vercel.
