import os
import uuid
import shutil
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from df.enhance import enhance, init_df, load_audio, save_audio

app = FastAPI(title="Free Voice Noise Removal API")

model, df_state, _ = init_df()

TEMP_DIR = "temp_audio"
os.makedirs(TEMP_DIR, exist_ok=True)

@app.get("/")
def home():
    return {"status": "Running", "message": "Voice Noise Removal API is active!"}

@app.post("/remove-noise")
async def remove_noise(file: UploadFile = File(...)):
    file_id = str(uuid.uuid4())
    ext = os.path.splitext(file.filename)[1] or ".wav"
    input_path = os.path.join(TEMP_DIR, f"{file_id}_in{ext}")
    output_path = os.path.join(TEMP_DIR, f"{file_id}_clean.wav")

    try:
        with open(input_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        audio, _ = load_audio(input_path, sr=df_state.sr())
        enhanced_audio = enhance(model, df_state, audio)
        save_audio(output_path, enhanced_audio, df_state.sr())

        if os.path.exists(input_path):
            os.remove(input_path)

        return FileResponse(
            output_path, 
            media_type="audio/wav", 
            filename=f"clean_{file.filename}.wav"
        )
    except Exception as e:
        if os.path.exists(input_path):
            os.remove(input_path)
        raise HTTPException(status_code=500, detail=str(e))
