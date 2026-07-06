import discord
from discord.ext import commands
from google import genai
from google.genai import types
from dotenv import load_dotenv
import os
import json

load_dotenv()
#Environment Variables
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")


client = genai.Client()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True          # Required to find users by username

bot = commands.Bot(command_prefix="!", intents=intents)

# Simple tracking database (Resets if bot restarts)
# Structure: { user_id: balance_amount }
balances = {}

def saveQnA(filePath, question, answer):
    msgNum=1
    if os.path.exists(filePath):
        with open(filePath,'r') as f:
            msgNum = sum(1 for _ in f) + 1
    
    entry = {
        f"Message {msgNum}":{
            "question":question.lower(),
            "answer":answer
        }
    }

    with open(filePath, 'a') as f:
        f.write(json.dumps(entry) + '\n')

def searchQnA(filePath, searchPhrase):
    with open(filePath, 'r') as f:
        for line in f:
            jsonLine = json.loads(line)
            lineNum = list(jsonLine)[0]
            if searchPhrase in jsonLine[lineNum]["question"]:
                return jsonLine[lineNum]["answer"] #Usecase will be somethin like: answr_I_want = searchQnA(blablabla,blablabla)   
        print("Information was not found, generating new answer.") 
        return "0x0001NOTFOUND"

def get_balance(user_id):
    """Helper to fetch balance or initialize a new account with starting cash."""
    if user_id not in balances:
        balances[user_id] = 50000  # Free starting dollaridoos for testing
    return balances[user_id]

@bot.event
async def on_ready():
    print(f'Bot is online as {bot.user.name}')

@bot.command()
async def transfer(ctx, amount: int, *, target_username: str):
    """Transfer dollaridoos to another user via DM. Example: !transfer 2000 usernameBeta"""
    
    # 1. Enforce that this command only works in DMs
    if not isinstance(ctx.channel, discord.DMChannel):
        return await ctx.send(":x: Please use this command in my DMs to keep your transfers private!")

    sender = ctx.author

    # 2. Validate the amount
    if amount <= 0:
        return await ctx.send(":x: You must transfer a positive amount of dollaridoos.")

    # 3. Check if sender has enough money
    sender_balance = get_balance(sender.id)
    if sender_balance < amount:
        return await ctx.send(f":x: You don't have enough dollaridoos! Your balance: **{sender_balance}**")

    # 4. Search for the target user by username
    target_user = None
    clean_target_name = target_username.lower().strip()

    # Loop through all users the bot can see across its mutual servers
    for user in bot.users:
        if user.name.lower() == clean_target_name:
            target_user = user
            break

    # 5. Handle user lookups and edge cases
    if not target_user:
        return await ctx.send(f":x: Could not find a user named **{target_username}**. Make sure they share a server with me!")

    if target_user.id == sender.id:
        return await ctx.send(":x: You cannot transfer dollaridoos to yourself!")

    # 6. Process the transaction
    balances[sender.id] -= amount
    
    # Initialize the receiver's balance if they don't have one yet, then add funds
    get_balance(target_user.id) 
    balances[target_user.id] += amount

    # 7. Confirm to the sender
    await ctx.send(f":white_check_mark: You successfully sent **{amount}** dollaridoos to **{target_user.name}**!")

    # 8. Alert the receiver in their DMs
    try:
        await target_user.send(f":moneybag: **{sender.name}** has sent you **{amount}** dollaridoos!")
    except discord.Forbidden:
        # This handles situations where the target user has closed DMs
        await ctx.send(f":warning: The transfer went through, but I couldn't send a DM to **{target_user.name}** because their privacy settings block my messages.")


#INFO FILE FOR THE QUERY COMMANDS
infoFile = "publicInformation.md"
#QUERY DUMP FILE
dumpFile = "dumpFile.jsonl"

@bot.command()
async def query(ctx,* ,topic: str):
    await ctx.send("Checking information. Please wait one moment.")

    try:
        with open(infoFile,"r",encoding="utf-8") as file:
            knowledgeBase = file.read()
            
    except FileNotFoundError:
        await ctx.send("Error occured. 0x2")
        print("FAILED! FILE NOT FOUND")
        return
    
    #attempt the search
    searchAns = str(searchQnA(dumpFile,topic))

    if searchAns == "0x0001NOTFOUND":
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=topic,
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "You are an artificial intelligence. Use the following reference documentation "
                        "to accurately answer the user's question. If the answer cannot be found "
                        f"in the documentation, politely say so. DO NOT HALLUCINATE INFORMATION. \n\n[DOCUMENTATION]\n{knowledgeBase}"
                    )
                )
            )

            response=response.text

            if response:
                if len(response) > 2000:
                    for i in range(0,len(response),2000):
                        await ctx.send(response[i:i+2000])
                else:
                    await ctx.send(response)
                    saveQnA(dumpFile,topic,response)
                    
            else:
                await ctx.send("Error occured. 0xA") 
                print("Failed! no response!")
            searchAns = ""

        except Exception as e:
            await ctx.send(f"Error occured. 0x1")
            print("Error occured. General exception")
            searchAns = ""
    else:

        await ctx.send(searchAns)



@bot.command()
async def balance(ctx):
    """Check your current balance."""
    bal = get_balance(ctx.author.id)
    await ctx.send(f":dollar: You currently have **{bal}** dollaridoos.")

bot.run(DISCORD_TOKEN)