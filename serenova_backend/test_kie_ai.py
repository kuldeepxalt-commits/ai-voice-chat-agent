import asyncio
import os
import sys

# Add the backend directory to the path so we can import our modules
backend_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(backend_dir)

from ai_chat_engine import generate_response

async def test_kie_ai():
    print("🚀 Testing KIE AI integration...")
    try:
        response, conv_id = await generate_response("Hello, can you help me relax?")
        print("\n✅ Success!")
        print(f"Conversation ID: {conv_id}")
        print(f"AI Response: {response}")
    except Exception as e:
        print(f"\n❌ Failed: {e}")

if __name__ == "__main__":
    asyncio.run(test_kie_ai())
