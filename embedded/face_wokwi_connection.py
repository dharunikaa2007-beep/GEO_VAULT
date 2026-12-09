
from wokwi_client import WokwiClientSync
from getpass import getpass

token = getpass("Enter your Wokwi API token: ")

client = WokwiClientSync(token)

try:
    result = client.connect()
    print("Connected to Wokwi successfully!")
    print("Server information:", result)
except Exception as error:
    print("Connection failed:", error)
finally:
    client.disconnect()
