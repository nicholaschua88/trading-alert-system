# Northstar Local Dashboard

Local web interface for the trading-alert system. It provides the chart/watchlist dashboard and a configuration form that can export the scanner's `.env` file.

The interface is decision support only. It has no broker connection and cannot place orders.

## Run locally

Requires Node.js 22.13 or newer.

```bash
npm install
npm run dev
```

Open `http://localhost:3000`.

## Validate

```bash
npm run build
```

Configuration entered in the interface is saved in that browser's local storage. Use **Export .env** and place the downloaded file in the project root when you want the Python scanner to use those settings. Never commit the resulting `.env` file.
