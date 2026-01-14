# from yahoo_finance import YahooFinanceAPI
from yfinanceapi import YahooFinanceAPI
import json
import yfinance as yf
# dat = yf.Ticker("BMO.TO")


# info = dict(dat.info)

# price = dat.history(period="1d")["Close"][0]

# # Pretty-print as JSON
# print(json.dumps(price, indent=4))

# service = YahooFinanceAPI();



# quote = service.validate_symbol("ZSP.TO")

# print(quote)

# json_data = json.dumps(quote.to_dict(), indent=4)
# print(json_data)


# Test USD/CAD rate
usdcad = yf.Ticker("CAD=X")
data = usdcad.history(period="1d")
current_rate = data["Close"].iloc[-1]
print(f"Current USD/CAD rate: {current_rate}")
