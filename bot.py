import discord
from discord.ext import commands, tasks
import random

# ! prefix (sorry to all espanol folks)
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# better database
# Structure: { TICKER: { price, owner_id, total_supply, available_shares, vault } }
economy = {}

# Fictional Companies & Starting Stock Prices
stocks = {
    "AMCO": {
        "name": "AMCO",
        "price": 100.0,
        "owner": None,              # None means owned by the "system" initially
        "total_supply": 500,        # Max shares that exist
        "available_shares": 500,    # Shares currently up for grabs in the market
        "vault": 5000.0             # Company's cash reserves
    },
    "ALKO": {
        "name": "ALKO Ltd.",
        "price": 10.0,
        "owner": None,              # None means owned by the "system" initially
        "total_supply": 5000,        # Max shares that exist
        "available_shares": 5000,    # Shares currently up for grabs in the market
        "vault": 5000.0             # Company's cash reserves
    }
}

# Helper function to ensure user profile exists
def get_user_data(user_id):
    if user_id not in economy:
        economy[user_id] = {
            "balance": 2000,  # Given a bit more starting cash to test company creation
            "stocks": {}
        }
    return economy[user_id]

@bot.event
async def on_ready():
    print(f'Bot is online as {bot.user.name}!')
    stock_updater.start() # Start the stock market simulation loop

# Background task: Updates stock prices every 60 seconds
@tasks.loop(seconds=60)
async def stock_updater():
    for ticker in stocks:
        co = stocks[ticker]
        change = random.uniform(-0.03, 0.03)
        
        circulating_percentage = (co["total_supply"] - co["available_shares"]) / max(co["total_supply"], 1)
        if circulating_percentage > 0.7:
            change += random.uniform(0.01, 0.04) 
            
        co["price"] = round(co["price"] * (1 + change), 2)
        if co["price"] < 1.0:
            co["price"] = 1.0

# --- ECONOMY COMMANDS ---

@bot.command()
async def balance(ctx):
    """Check your cash balance."""
    data = get_user_data(ctx.author.id)
    await ctx.send(f":dollar: **{ctx.author.display_name}**, you have **${data['balance']:.2f}** cash.")

@bot.command()
async def work(ctx):
    """Work to earn server currency."""
    data = get_user_data(ctx.author.id)
    earnings = random.randint(10000, 30000)
    data['balance'] += earnings
    await ctx.send(f":briefcase: You worked and earned **${earnings}**! Balance: **${data['balance']:.2f}**")

# --- STOCK MARKET COMMANDS ---

@bot.command()
async def market(ctx):
    """View all companies, their owners, and available stock supply."""
    msg = ":chart_with_upwards_trend: **Stock Market:**\n"
    for ticker, info in stocks.items():
        owner_name = f"<@{info['owner']}>" if info['owner'] else "System"
        msg += (f"• **{ticker}** ({info['name']}) | Price: **${info['price']:.2f}**\n"
                f"  Owner: {owner_name} | Supply: **{info['available_shares']}/{info['total_supply']}** shares left\n")
    await ctx.send(msg)

@bot.command()
async def buy(ctx, ticker: str, amount: int):
    """Buy shares from a company's circulating supply."""
    ticker = ticker.upper()
    if ticker not in stocks:
        return await ctx.send(":x: Company not found.")
    if amount <= 0:
        return await ctx.send(":x: Invalid amount.")

    co = stocks[ticker]
    if co["available_shares"] < amount:
        return await ctx.send(f":x: Market shortage! There are only **{co['available_shares']}** shares available to buy.")

    data = get_user_data(ctx.author.id)
    cost = co["price"] * amount

    if data['balance'] < cost:
        return await ctx.send(f":x: You need **${cost:.2f}** but only have **${data['balance']:.2f}**.")

    # Process Transaction
    data['balance'] -= cost
    data['stocks'][ticker] = data['stocks'].get(ticker, 0) + amount
    
    co["available_shares"] -= amount
    co["vault"] += cost 
    print(f'{ctx.author.display_name} BOUGHT {amount} of {ticker}')

    await ctx.send(f":white_check_mark: Bought **{amount}** shares of **{ticker}** for **${cost:.2f}**!")

@bot.command()
async def sell(ctx, ticker: str, amount: int):
    """Sell shares back to the company vault."""
    ticker = ticker.upper()
    if ticker not in stocks:
        return await ctx.send(":x: Company not found.")
    if amount <= 0:
        return await ctx.send(":x: Invalid amount.")

    data = get_user_data(ctx.author.id)
    if data['stocks'].get(ticker, 0) < amount:
        return await ctx.send(":x: You don't own that many shares.")

    co = stocks[ticker]
    payout = co["price"] * amount

    if co["vault"] < payout:
        return await ctx.send(f":x: The company **{ticker}** is illiquid! Its vault only has **${co['vault']:.2f}** and cannot afford to buy back your shares right now.")

    # Process Transaction
    data['stocks'][ticker] -= amount
    data['balance'] += payout
    
    co["available_shares"] += amount
    co["vault"] -= payout 
    print(f'{ctx.author.display_name} SOLD {amount} of {ticker}')
    await ctx.send(f":white_check_mark: Sold **{amount}** shares of **{ticker}** for **${payout:.2f}**!")

# --- USER COMPANY MANAGEMENT ---

@bot.command()
async def create_company(ctx, ticker: str, name: str, initial_supply: int):
    """Found a new company! Costs $1,500. Example: !create_company TESL Tesla 100"""
    ticker = ticker.upper()
    if ticker in stocks:
        return await ctx.send(":x: A company with that ticker already exists!")
    if len(ticker) > 5 or len(ticker) < 2:
        return await ctx.send(":x: Ticker must be between 2 and 5 characters.")
    if initial_supply <= 10:
        return await ctx.send(":x: Initial stock supply must be at least 10 shares.")

    data = get_user_data(ctx.author.id)
    creation_fee = 1500

    if data['balance'] < creation_fee:
        return await ctx.send(f":x: Creating a company costs **${creation_fee}**. You need more cash!")

    # Deduct fee and establish company
    data['balance'] -= creation_fee
    stocks[ticker] = {
        "name": name,
        "price": 50.0, 
        "owner": ctx.author.id,
        "total_supply": initial_supply,
        "available_shares": initial_supply,
        "vault": 0.0
    }
    await ctx.send(f":office: :tada: **{ctx.author.display_name}** has founded **{name} ({ticker})** with a circulating supply of **{initial_supply}** shares!")

@bot.command()
async def issue_shares(ctx, ticker: str, amount: int):
    """Company Owners Only: Dilute/increase the total stock supply. Example: !issue_shares TESL 50"""
    ticker = ticker.upper()
    if ticker not in stocks:
        return await ctx.send(":x: Company not found.")
    
    co = stocks[ticker]
    if co["owner"] != ctx.author.id:
        return await ctx.send(":lock: You do not own this company!")
    if amount <= 0:
        return await ctx.send(":x: You must issue a positive number of shares.")

    co["total_supply"] += amount
    co["available_shares"] += amount
    await ctx.send(f":chart_with_downwards_trend: **{ticker}** has issued **{amount}** new shares into the market. Total supply is now **{co['total_supply']}**.")

@bot.command()
async def withdraw(ctx, ticker: str, amount: float):
    """Company Owners Only: Take cash out of your company's vault. Example: !withdraw TESL 500"""
    ticker = ticker.upper()
    if ticker not in stocks:
        return await ctx.send(":x: Company not found.")
    
    co = stocks[ticker]
    if co["owner"] != ctx.author.id:
        return await ctx.send(":lock: You do not own this company!")
    if amount <= 0 or amount > co["vault"]:
        return await ctx.send(":x: Invalid withdrawal amount or insufficient vault funds.")

    co["vault"] -= amount
    data = get_user_data(ctx.author.id)
    data["balance"] += amount
    await ctx.send(f":moneybag: You successfully withdrew **${amount:.2f}** from **{ticker}**'s vault to your personal balance!")

@bot.command()
async def company_status(ctx, ticker: str):
    """Check the financial health and vault of a specific company."""
    ticker = ticker.upper()
    if ticker not in stocks:
        return await ctx.send(":x: Company not found.")
    
    co = stocks[ticker]
    owner_name = f"<@{co['owner']}>" if co['owner'] else "System"
    await ctx.send(f":office: **{co['name']} ({ticker}) Financial Status:**\n"
                   f"• Owner: {owner_name}\n"
                   f"• Stock Price: **${co['price']:.2f}**\n"
                   f"• Total Supply: **{co['total_supply']}**\n"
                   f"• Market Availability: **{co['available_shares']}** shares left\n"
                   f"• Vault Balance: **${co['vault']:.2f}**")

# ⚠️ Replace with your actual token from the Discord Developer Portal
# bot.run('key goes here lol')