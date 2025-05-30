from .bot import TelegramBot

def main():
    bot = TelegramBot()
    bot.run()

def run_async():
    bot = TelegramBot()
    bot.run_async()

if __name__ == "__main__":
    run_async() 