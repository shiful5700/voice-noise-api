import os
import uuid
import shutil
import subprocess
import soundfile as sf
import noisereduce as nr
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse

app = FastAPI(title="Free Voice Noise Removal API")

TEMP_DIR = "temp_audio"
os.makedirs(TEMP_DIR, exist_ok=True)

def cleanup_files(*paths):
    for path in paths:
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass

@app.get("/")
def home():
    return {"status": "Running", "message": "Fast & Lightweight Voice Noise Removal API is active!"}

@app.post("/remove-noise")
async def remove_noise(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    file_id = str(uuid.uuid4())
    ext = os.path.splitext(file.filename)[1] or ".wav"
    raw_input_path = os.path.join(TEMP_DIR, f"{file_id}_raw{ext}")
    converted_wav_path = os.path.join(TEMP_DIR, f"{file_id}_converted.wav")
    output_path = os.path.join(TEMP_DIR, f"{file_id}_clean.wav")

    try:
        # ১. আপলোড করা ফাইল সেভ করা
        with open(raw_input_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # ২. FFmpeg দিয়ে যেকোনো ফরম্যাট/ভাঙা হেডারকে খাঁটি 16kHz Mono WAV-এ কনভার্ট করা
        ffmpeg_cmd = [
            "ffmpeg", "-y", "-i", raw_input_path,
            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
            converted_wav_path
        ]
        process = subprocess.run(ffmpeg_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if process.returncode != 0 or not os.path.exists(converted_wav_path):
            raise Exception("Invalid or unsupported audio file format.")

        # ৩. অডিও লোড করে AI Spectral Gating দিয়ে নয়েজ রিমুভ করা
        data, rate = sf.read(converted_wav_path)
        reduced_noise = nr.reduce_noise(
            y=data,
            sr=rate,
            stationary=False,
            prop_decrease=0.85
        )

        # ৪. পরিষ্কার অডিও সেভ করা
        sf.write(output_path, reduced_noise, rate)

        # রেসপন্স পাঠানোর পর টেম্পোরারি ফাইলগুলো মুছে ফেলা
        background_tasks.add_task(cleanup_files, raw_input_path, converted_wav_path, output_path)

        return FileResponse(
            output_path,
            media_type="audio/wav",
            filename=f"clean_{os.path.splitext(file.filename)[0]}.wav"
        )

    except Exception as e:
        cleanup_files(raw_input_path, converted_wav_path, output_path)
        raise HTTPException(status_code=500, detail=str(e))
