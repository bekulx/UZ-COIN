# UZCOIN — Render deploy

## 1. Bot token
BotFather orqali bot yarating va tokenni oling.

## 2. GitHub
Ushbu papkadagi fayllarni GitHub repository'ga yuklang.

## 3. Render
Render → New → Blueprint → GitHub repository'ni tanlang.
`render.yaml` servisni sozlaydi.

Render Environment bo‘limida:
- `BOT_TOKEN`: BotFather tokeni
- `APP_URL`: Render bergan URL, masalan `https://uzcoin-game.onrender.com`

`APP_URL` ni kiritgandan keyin servisni qayta deploy qiling.

## 4. Tekshirish
`https://SIZNING-URL/health` manzilida `{"status":"ok","service":"uzcoin"}` chiqishi kerak.
Telegram botga `/start` yuboring va “O‘yinni boshlash” tugmasini bosing.

## Eslatma
- Bu MVP: tap, energy, serverdagi coin balansi va kunlik bonus ishlaydi.
- Upgrade, referral, tasks, leaderboard va admin panel hali keyingi bosqichlarda qo‘shiladi.
- Render Free xizmatlari uxlab qolishi mumkin. SQLite fayli doimiy disk bo‘lmasa deploy/restart paytida yo‘qolishi mumkin. Haqiqiy ishga tushirishdan oldin persistent disk yoki PostgreSQL ulang.
- Coinlar hozircha faqat o‘yin ichidagi virtual ball, token yoki pul emas.
- `APP_URL` aynan `https://` bilan boshlanishi kerak.
