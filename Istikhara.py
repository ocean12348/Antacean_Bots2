import discord
from discord.ext import commands
from google import genai
from google.genai import types
from dotenv import load_dotenv
import os
import json
import random
load_dotenv()
#Environment Variables
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")


client = genai.Client()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
moneyFile = "moneyFile.jsonl"

bot = commands.Bot(command_prefix="!", intents=intents)



# --ECONOMY-- WRITING AND READING MONEY AMOUNTS

def writeMoney(data):
    with open(moneyFile, 'w') as f:
        json.dump(data, f, indent=4)
    

def readMoney():
    try:
        with open(moneyFile, 'r') as f:
            return json.load(f)  
    except (FileNotFoundError, json.JSONDecodeError):
        # file not found or file empty will return that instead
        return {}


#--SAROM MECHANISM-- WRITING AND READING QnA QUESTIONS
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
    phrase = searchPhrase.lower()
    with open(filePath, 'r') as f:
        for line in f:
            jsonLine = json.loads(line)
            lineNum = list(jsonLine)[0]
            if phrase in jsonLine[lineNum]["question"]:
                return jsonLine[lineNum]["answer"] #Usecase will be somethin like: answr_I_want = searchQnA(blablabla,blablabla)   
        print("Information was not found, generating new answer.") 
        return "0x0001NOTFOUND"


@bot.event
async def on_ready():
    print(f'Bot is online as {bot.user.name}')


@bot.command()
async def transfer(ctx, amount: int, *, target_username: str):
    sender = ctx.author
    senderID = str(sender.id)
#validate amount
    if amount <= 0:
        return await ctx.send(":x: Transfer must be a positive amount of money.")

    bank = readMoney() #dump full list into this one variable
    if senderID not in bank:
        #make new account if this is user first time transferring
        bank[senderID] = {"balance":1000}

#check if ya got money
    senderBalance = bank[senderID]["balance"]
    if senderBalance < amount:
        return await ctx.send(":x: Transfer must be less than your entire account.")
    
    #check if the target usr exists
    targetUser = None
    for user in bot.users:
        if user.name.lower() == target_username:
            targetUser=user
    
    if not targetUser:
        return await ctx.send(f":x: Could not find a person named **{target_username}**. Make sure they are in the Antacean!")
    
    if targetUser.id == sender.id:
        return await ctx.send(f":x: You cannot send money to yourself!")
    
    targetUserID = str(targetUser.id)

    if targetUserID not in bank:
        #make new account if this is user first time transferring
        bank[targetUserID] = {"balance":1000}

    # Send the money
    bank[targetUserID]["balance"] += amount
    bank[senderID]["balance"] -= amount

    #Put the data back into the file
    writeMoney(bank)

    #Confirmation
    await ctx.send(f":white_check_mark: You successfully sent **{amount}** ARK to **{targetUser.name}**!")

    # alert target user
    try:
        await targetUser.send(f":moneybag: **{sender.name}** has sent you **{amount}** ARK!")
    except discord.Forbidden:
        await ctx.send(f":warning: The transfer went through, but I couldn't send a DM to **{targetUser.name}** because their privacy settings block my messages.")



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
                        "Use the following reference documentation. "
                        "to accurately answer the user's question. If the answer cannot be found "
                        "in the documentation, politely say so. "
                        f"DO NOT HALLUCINATE INFORMATION. \n\n[DOCUMENTATION]\n{knowledgeBase}"
                        "Second documentation: https://docs.google.com/document/d/1NRPHiiLyzFqwcKdWcrBXitAcq5tOTvJf10YAm94eoT8/export?format=txt"
                    )
                )
            )

            response=response.text

            if response:
                if len(response) > 2000:
                    for i in range(0,len(response),2000):
                        await ctx.send(response[i:i+2000])
                        print(f"Sent Response number {i}")
                else:
                    await ctx.send(response)
                    print("Sent Response!")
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
    await ctx.send(f":dollar: You currently have **{bal}** ARK.")
    
    
#Dump money data into chat
@bot.command()
async def allInfo(ctx)
	if ctx.author.name not "codey6001":
    	await ctx.send("Only the GM can use this command!")
        return
    else: 
    	data = readMoney()
    	ctx.send(data)
    	

bot.run(DISCORD_TOKEN)