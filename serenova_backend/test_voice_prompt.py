import asyncio
import os
import sys

# Add the backend directory to the path so we can import our modules
backend_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(backend_dir)

from ai_chat_engine import generate_response

async def test_voice_prompt():
    print("🚀 Testing VOICE MODE prompt...")
    try:
        response, conv_id = await generate_response("I'm feeling a bit anxious.", mode="voice")
        print("\n✅ Success!")
        print(f"AI Response (VOICE): {response}")
    except Exception as e:
        print(f"\n❌ Failed: {e}")

if __name__ == "__main__":
    asyncio.run(test_voice_prompt())
