import requests
import json
import os

def test_voice_chat(audio_file_path):
    url = "http://localhost:8000/voice-chat"
    
    if not os.path.exists(audio_file_path):
        print(f"❌ Audio file not found: {audio_file_path}")
        return

    print(f"🚀 Sending audio file: {audio_file_path}")
    
    files = {
        'audio': (os.path.basename(audio_file_path), open(audio_file_path, 'rb'), 'audio/wav')
    }
    data = {
        'voice': 'female_default'
    }

    try:
        response = requests.post(url, files=files, data=data)
        
        if response.status_code == 200:
            print("✅ Voice chat success!")
            
            # Extract headers (metadata)
            transcribed = response.headers.get("X-Transcribed-Text")
            ai_response = response.headers.get("X-AI-Response")
            
            print(f"Transcribed: {transcribed}")
            print(f"AI Response: {ai_response}")
            
            # Save the result audio
            output_file = "response_voice.mp3"
            with open(output_file, "wb") as f:
                f.write(response.content)
            print(f"🔊 AI voice response saved to: {output_file}")
        else:
            print(f"❌ Failed with status code {response.status_code}")
            print(f"Response: {response.text}")
            
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    # You can use any small wav file here. 
    # If you don't have one, this will fail.
    # You can create one or provide a path to an existing one.
    test_voice_chat("test_audio.wav")
