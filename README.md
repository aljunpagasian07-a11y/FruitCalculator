# 🍉 Fruit Sales Tracker

A phone-shaped, mobile-first desktop app for fruit sellers. Pick a fruit, tap the weight on the big keypad, add it to a cart, take payment, and see your **earnings and profit**.

Built with Python and [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter).

<!-- Add screenshots here after you run the app:
![Sell](screenshots/sell.png) ![Stats](screenshots/stats.png)
-->

## ✨ Features

**Selling**
- 🍎 Tap-to-pick fruit buttons with emoji and price
- 🔢 Big on-screen keypad (or use your keyboard), kg / grams switch, quick ¼ ½ 1 2 kg buttons
- 💵 Live price while you type, with the profit on that sale
- ✏️ Change the price per kg for a single sale
- 🧺 Cart for several fruits per customer
- 🏷 Discounts by amount or by percent
- 💰 Cash received with quick buttons and automatic **change**
- 📝 Notes per sale (customer name, suki, etc.)
- ⚡ "Sell Now" for one-tap single sales
- 🧾 Receipts you can view and copy

**Tracking**
- 📋 Sales records filtered by Today, 7 Days, Month or All, with search
- 📊 Stats: sales, gross profit, expenses, net profit, kilos, average sale, best seller
- 📈 7-day chart (sales or profit) and a per-fruit breakdown with margins
- 💸 Expense tracker (transport, bags, ice, rent...) that reduces your net profit
- 🎯 Daily profit goal with a progress bar

**Customize and keep safe**
- 🍇 Add, edit and delete your own fruits, prices and buying costs
- 🌙 Light, dark or system mode, plus 4 accent colours
- 🏪 Your own shop name and currency symbol
- 📤 Export sales to CSV (opens in Excel)
- 🗄 Backup and restore everything as JSON
- 💾 Auto-save after every change
- 🔁 Automatically imports `sales.csv` from version 1

## 🚀 Getting Started

You need [Python 3.8+](https://www.python.org/downloads/).

```bash
git clone https://github.com/YOUR-USERNAME/fruit-sales-tracker.git
cd fruit-sales-tracker

python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
python main.py
```

> On some Linux systems you may also need: `sudo apt install python3-tk`

## 🧺 How to Use

1. **Sell tab:** pick a fruit, type the weight, then tap **Add to Cart** (or **Sell Now**).
2. **Cart tab:** add a discount, enter the cash received to see the change, then **Complete Sale**.
3. **Records tab:** tap any sale to see or copy its receipt, or delete it.
4. **Stats tab:** see how much you earned and how much profit you made.
5. **Menu tab:** set your fruit prices and buying costs, add expenses, and change settings.

Set your **buying cost per kg** under Menu › Fruits & Prices so your profit is correct. Until you do, profit equals sales.

**Keyboard (on a computer):** digits and `.` type the weight, `Backspace` deletes, `Enter` adds to cart.

## 📁 Project Structure

```
fruit-sales-tracker/
├── main.py            # the whole app
├── requirements.txt
├── README.md
├── LICENSE
└── .gitignore         # keeps your private data.json out of GitHub
```

Your data lives in `data.json` next to `main.py` and is created automatically. It is listed in `.gitignore`, so your records stay private.

## 📦 Make a Standalone .exe (optional)

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --collect-all customtkinter main.py
```

The app will be in the `dist/` folder.

## 📱 About "mobile first"

The layout is designed like a phone app: one column, large touch-friendly buttons and a bottom tab bar. It still runs as a desktop window (it opens phone-sized, and you can resize it). CustomTkinter does not run on Android or iOS itself.

## 📄 License

MIT. See [LICENSE](LICENSE). Replace `Your Name` in the license file with your own name.
