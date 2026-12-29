import math
import os
import subprocess
import wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ================= KONFIGURASI =================
WIDTH, HEIGHT = 1080, 1920
FPS = 30
PIPER_MODEL = "models/id_ID-news_tts-medium.onnx"
OUT_DIR = "build_tmp"
os.makedirs(OUT_DIR, exist_ok=True)

SCENES = [
    {
        "id": 1,
        "text": "Pernah kepikiran nggak, kenapa setahun cuma ada 12 bulan? Kenapa nggak 10 biar gampang diitung, atau 13 biar dapet gaji lebih banyak?",
        "headline": "KENAPA CUMA\n12 BULAN?!",
        "mood": "confused",
        "visual": "hook_numbers",
        "bg": (20, 24, 38),
        "accent": (255, 196, 61),
    },
    {
        "id": 2,
        "text": "Ternyata, dulu banget orang Romawi itu cuma punya 10 bulan dalam setahun! Mulai dari Maret sampai Desember. Januari dan Februari? Nggak ada.",
        "headline": "DULU CUMA\n10 BULAN!",
        "mood": "shock",
        "visual": "roman_cal",
        "bg": (38, 22, 28),
        "accent": (255, 99, 71),
    },
    {
        "id": 3,
        "text": "Nah, kenapa akhirnya jadi 12? Jawabannya ada di langit. Dalam sekali putaran Bumi mengelilingi Matahari, Bulan itu menyelesaikan sekitar 12 kali siklus purnama.",
        "headline": "12 SIKLUS\nPURNAMA",
        "mood": "point",
        "visual": "orbit",
        "bg": (15, 23, 42),
        "accent": (56, 189, 248),
    },
    {
        "id": 4,
        "text": "Karena 10 bulan bikin kalender makin meleset dari musim panen, raja Romawi akhirnya nambahin Januari dan Februari biar sinkron sama siklus alam.",
        "headline": "+ JANUARI &\nFEBRUARI",
        "mood": "happy",
        "visual": "add_months",
        "bg": (19, 38, 34),
        "accent": (52, 211, 153),
    },
    {
        "id": 5,
        "text": "Uniknya lagi, angka 12 itu bisa dibagi 2, 3, 4, dan 6. Jadi jauh lebih enak dipakai buat membagi musim dan jadwal kerja.",
        "headline": "12 ÷ 2, 3, 4, 6\nPAS BANGET!",
        "mood": "happy",
        "visual": "division",
        "bg": (30, 24, 48),
        "accent": (167, 139, 250),
    },
    {
        "id": 6,
        "text": "Menurut kamu, mending setahun tetep 12 bulan, atau diubah jadi 13 bulan biar tiap bulan pas 28 hari? Tulis di komentar!",
        "headline": "12 BULAN ATAU\n13 BULAN?",
        "mood": "confused",
        "visual": "cta",
        "bg": (22, 25, 35),
        "accent": (251, 146, 60),
    },
]


def get_font(size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


FONT_TITLE = get_font(92)
FONT_SUB = get_font(44)
FONT_BIG = get_font(120)
FONT_CARD = get_font(40)


# ================= 1. PIPER TTS (OFFLINE) =================
def generate_tts():
    for s in SCENES:
        out_wav = f"{OUT_DIR}/scene_{s['id']}.wav"
        # length-scale 0.92 sedikit mempercepat tempo biar pas buat Reels
        proc = subprocess.Popen(
            [
                "piper",
                "--model", PIPER_MODEL,
                "--length-scale", "0.92",
                "--output_file", out_wav,
            ],
            stdin=subprocess.PIPE,
            text=True,
        )
        proc.communicate(input=s["text"])
        if proc.returncode != 0:
            raise RuntimeError(f"Piper gagal pada scene {s['id']}")


def get_audio_duration(path):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ]
    out = subprocess.check_output(cmd).decode().strip()
    return float(out)


# ================= 2. BGM PROSEDURAL =================
def generate_bgm(total_duration, out_wav):
    sr = 44100
    t = np.linspace(0, total_duration, int(sr * total_duration), endpoint=False)
    chords = [
        [220.0, 261.63, 329.63],
        [174.61, 220.0, 261.63],
        [261.63, 329.63, 392.0],
        [196.0, 246.94, 293.66],
    ]
    audio = np.zeros_like(t)
    beat_len = 2.0
    chord_idx = (np.floor(t / beat_len).astype(int)) % 4
    for c_i, freqs in enumerate(chords):
        mask = (chord_idx == c_i)
        sub_t = t[mask]
        env = 0.5 + 0.5 * np.sin(2 * np.pi * (sub_t % beat_len) / beat_len - np.pi / 2)
        wave_c = sum(np.sin(2 * np.pi * f * sub_t) for f in freqs) / 3.0
        audio[mask] = wave_c * env * 0.08

    pulse = np.exp(-((t % 0.5) * 8.0)) * np.sin(2 * np.pi * 65 * t) * 0.06
    audio = np.clip(audio + pulse, -0.9, 0.9)
    pcm = (audio * 32767).astype(np.int16)
    with wave.open(out_wav, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ================= 3. KARAKTER 2D & VISUAL =================
def draw_character(draw, cx, cy, mood, t):
    bob = int(math.sin(t * 5.0) * 10)
    cy += bob

    draw.rounded_rectangle([cx - 120, cy + 120, cx + 120, cy + 360], radius=55, fill=(71, 85, 105), outline=(255, 255, 255), width=6)
    draw.polygon([(cx - 30, cy + 120), (cx + 30, cy + 120), (cx, cy + 210)], fill=(255, 196, 61))
    draw.ellipse([cx - 115, cy - 115, cx + 115, cy + 115], fill=(255, 224, 189), outline=(255, 255, 255), width=6)
    draw.pieslice([cx - 120, cy - 128, cx + 120, cy + 20], 180, 360, fill=(30, 41, 59))

    if mood == "confused":
        draw.ellipse([cx - 58, cy - 15, cx - 22, cy + 22], fill=(15, 23, 42))
        draw.ellipse([cx + 22, cy - 22, cx + 58, cy + 15], fill=(15, 23, 42))
        draw.line([cx - 65, cy - 35, cx - 20, cy - 22], fill=(15, 23, 42), width=7)
        draw.line([cx + 20, cy - 42, cx + 65, cy - 28], fill=(15, 23, 42), width=7)
        draw.arc([cx - 32, cy + 40, cx + 32, cy + 70], 180, 360, fill=(15, 23, 42), width=7)
        q_y = cy - 170 + int(math.sin(t * 7) * 12)
        draw.text((cx + 120, q_y), "?", font=FONT_BIG, fill=(255, 196, 61))
        draw.text((cx - 175, q_y + 30), "?", font=FONT_TITLE, fill=(255, 120, 120))
    elif mood == "shock":
        draw.ellipse([cx - 62, cy - 25, cx - 18, cy + 25], fill=(255, 255, 255), outline=(15, 23, 42), width=4)
        draw.ellipse([cx + 18, cy - 25, cx + 62, cy + 25], fill=(255, 255, 255), outline=(15, 23, 42), width=4)
        draw.ellipse([cx - 48, cy - 10, cx - 32, cy + 10], fill=(15, 23, 42))
        draw.ellipse([cx + 32, cy - 10, cx + 48, cy + 10], fill=(15, 23, 42))
        draw.ellipse([cx - 26, cy + 38, cx + 26, cy + 84], fill=(15, 23, 42))
    elif mood == "point":
        draw.ellipse([cx - 56, cy - 15, cx - 22, cy + 20], fill=(15, 23, 42))
        draw.ellipse([cx + 22, cy - 15, cx + 56, cy + 20], fill=(15, 23, 42))
        draw.arc([cx - 35, cy + 35, cx + 35, cy + 75], 0, 180, fill=(15, 23, 42), width=7)
        draw.line([cx + 110, cy + 160, cx + 175, cy + 15], fill=(255, 224, 189), width=26)
        draw.ellipse([cx + 158, cy - 20, cx + 192, cy + 14], fill=(255, 224, 189))
    else:
        draw.ellipse([cx - 56, cy - 15, cx - 22, cy + 20], fill=(15, 23, 42))
        draw.ellipse([cx + 22, cy - 15, cx + 56, cy + 20], fill=(15, 23, 42))
        draw.arc([cx - 42, cy + 28, cx + 42, cy + 80], 0, 180, fill=(15, 23, 42), width=8)


def draw_visual(draw, visual, accent, t, local_t, dur):
    prog = min(1.0, local_t / max(dur, 0.1))
    cy = 720

    if visual == "hook_numbers":
        nums = [("10?", 260, (255, 100, 100)), ("12!", 540, accent), ("13?", 820, (125, 211, 252))]
        for label, x, col in nums:
            scale_y = int(math.sin(t * 6 + x) * 18)
            draw.rounded_rectangle([x - 115, cy - 110 + scale_y, x + 115, cy + 110 + scale_y], radius=36, fill=(35, 42, 62), outline=col, width=7)
            bbox = draw.textbbox((0, 0), label, font=FONT_BIG)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            draw.text((x - tw / 2, cy - th / 2 + scale_y - 10), label, font=FONT_BIG, fill=col)

    elif visual == "roman_cal":
        cols, rows = 5, 2
        w_box, h_box, gap = 150, 130, 22
        start_x = (WIDTH - (cols * w_box + (cols - 1) * gap)) // 2
        start_y = cy - 140
        for i in range(10):
            r, c = divmod(i, cols)
            x0 = start_x + c * (w_box + gap)
            y0 = start_y + r * (h_box + gap)
            fill_c = accent if i < int(prog * 14) else (60, 40, 48)
            draw.rounded_rectangle([x0, y0, x0 + w_box, y0 + h_box], radius=22, fill=fill_c)
            txt = str(i + 1)
            bbox = draw.textbbox((0, 0), txt, font=FONT_CARD)
            draw.text((x0 + (w_box - (bbox[2] - bbox[0])) / 2, y0 + 38), txt, font=FONT_CARD, fill=(15, 23, 42) if fill_c == accent else (220, 220, 220))

    elif visual == "orbit":
        cx = WIDTH // 2
        draw.ellipse([cx - 68, cy - 68, cx + 68, cy + 68], fill=(255, 204, 51))
        r_earth = 230
        draw.ellipse([cx - r_earth, cy - r_earth, cx + r_earth, cy + r_earth], outline=(100, 116, 139), width=4)
        ang_e = t * 1.1
        ex = cx + r_earth * math.cos(ang_e)
        ey = cy + r_earth * math.sin(ang_e)
        draw.ellipse([ex - 36, ey - 36, ex + 36, ey + 36], fill=(56, 189, 248))
        ang_m = t * 6.5
        mx = ex + 78 * math.cos(ang_m)
        my = ey + 78 * math.sin(ang_m)
        draw.ellipse([mx - 14, my - 14, mx + 14, my + 14], fill=(241, 245, 249))

    elif visual == "add_months":
        cards = [("JAN", (52, 211, 153)), ("FEB", (52, 211, 153))]
        for i, (name, col) in enumerate(cards):
            slide = int((1 - min(1.0, prog * 2.2)) * 180)
            x = 320 + i * 440
            y = cy + (slide if i == 0 else -slide)
            draw.rounded_rectangle([x - 165, y - 105, x + 165, y + 105], radius=34, fill=col)
            bbox = draw.textbbox((0, 0), name, font=FONT_BIG)
            draw.text((x - (bbox[2] - bbox[0]) / 2, y - 62), name, font=FONT_BIG, fill=(15, 23, 42))

    elif visual == "division":
        divs = ["÷ 2 = 6", "÷ 3 = 4", "÷ 4 = 3", "÷ 6 = 2"]
        for i, txt in enumerate(divs):
            y = cy - 190 + i * 115
            pop = 0 if local_t > i * 0.4 else 80
            draw.rounded_rectangle([190 + pop, y, 890 - pop, y + 88], radius=24, fill=(48, 38, 76), outline=accent, width=5)
            bbox = draw.textbbox((0, 0), f"12 {txt}", font=FONT_SUB)
            draw.text((WIDTH / 2 - (bbox[2] - bbox[0]) / 2, y + 18), f"12 {txt}", font=FONT_SUB, fill=(255, 255, 255))

    elif visual == "cta":
        draw.rounded_rectangle([140, cy - 120, 940, cy + 120], radius=40, fill=(38, 43, 60), outline=accent, width=7)
        txt = "KOMEN DI BAWAH"
        bbox = draw.textbbox((0, 0), txt, font=FONT_SUB)
        draw.text((WIDTH / 2 - (bbox[2] - bbox[0]) / 2, cy - 26), txt, font=FONT_SUB, fill=accent)


def wrap_text(text, max_chars=30):
    words = text.split()
    lines, cur = [], []
    for w in words:
        if sum(len(x) for x in cur) + len(cur) + len(w) <= max_chars:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return "\n".join(lines)


def render_video():
    print("1) Generate suara Piper TTS (offline)...")
    generate_tts()

    durations = []
    concat_txt = f"{OUT_DIR}/audio_list.txt"
    with open(concat_txt, "w") as f:
        for s in SCENES:
            p = f"{OUT_DIR}/scene_{s['id']}.wav"
            durations.append(get_audio_duration(p))
            f.write(f"file '{os.path.abspath(p)}'\n")

    voice_all = f"{OUT_DIR}/voice_all.wav"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-c", "copy", voice_all
    ], check=True)

    total_dur = sum(durations)
    print(f"Total durasi: {total_dur:.2f} detik")

    bgm_wav = f"{OUT_DIR}/bgm.wav"
    print("2) Generate musik latar (BGM)...")
    generate_bgm(total_dur + 1.0, bgm_wav)

    mixed_audio = f"{OUT_DIR}/mixed.m4a"
    subprocess.run([
        "ffmpeg", "-y", "-i", voice_all, "-i", bgm_wav,
        "-filter_complex", "[0:a]volume=1.0[v];[1:a]volume=0.45[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2[out]",
        "-map", "[out]", "-c:a", "aac", "-b:a", "192k", mixed_audio
    ], check=True)

    print("3) Render frame 2D motion graphics...")
    raw_video = f"{OUT_DIR}/video_raw.mp4"
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{WIDTH}x{HEIGHT}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "22",
        raw_video
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

    global_t = 0.0
    for s, dur in zip(SCENES, durations):
        n_frames = max(1, int(round(dur * FPS)))
        wrapped_cap = wrap_text(s["text"], 30)
        for f_idx in range(n_frames):
            local_t = f_idx / FPS
            t = global_t + local_t
            img = Image.new("RGB", (WIDTH, HEIGHT), s["bg"])
            draw = ImageDraw.Draw(img)

            shake_x = int(math.sin(t * 45) * 8) if (s["id"] == 1 and local_t < 1.2) else 0

            prog_total = min(1.0, t / max(total_dur, 0.1))
            draw.rectangle([0, 0, int(WIDTH * prog_total), 16], fill=s["accent"])

            bbox_h = draw.multiline_bbox((0, 0), s["headline"], font=FONT_TITLE, align="center", spacing=12)
            hw = bbox_h[2] - bbox_h[0]
            draw.multiline_text((WIDTH / 2 - hw / 2 + shake_x, 150), s["headline"], font=FONT_TITLE, fill=s["accent"], align="center", spacing=12)

            draw_visual(draw, s["visual"], s["accent"], t, local_t, dur)
            draw_character(draw, WIDTH // 2 + shake_x, 1210, s["mood"], t)

            draw.rounded_rectangle([70, 1600, WIDTH - 70, 1840], radius=30, fill=(10, 12, 20), outline=s["accent"], width=4)
            bbox_c = draw.multiline_bbox((0, 0), wrapped_cap, font=FONT_SUB, align="center", spacing=8)
            cw, ch = bbox_c[2] - bbox_c[0], bbox_c[3] - bbox_c[1]
            draw.multiline_text((WIDTH / 2 - cw / 2, 1720 - ch / 2), wrapped_cap, font=FONT_SUB, fill=(255, 255, 255), align="center", spacing=8)

            proc.stdin.write(img.tobytes())
        global_t += dur

    proc.stdin.close()
    proc.wait()

    print("4) Gabungkan video + audio...")
    final_mp4 = "output_reels.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-i", raw_video, "-i", mixed_audio,
        "-c:v", "copy", "-c:a", "copy", "-shortest", final_mp4
    ], check=True)
    print(f"SELESAI! File: {final_mp4}")


if __name__ == "__main__":
    render_video()
), f"12 {txt}", font=FONT_SUB)
            draw.text((WIDTH / 2 - (bbox[2] - bbox[0]) / 2, y + 18), f"12 {txt}", font=FONT_SUB, fill=(255, 255, 255))

            elif visual == "division":
        divs = ["÷ 2 = 6", "÷ 3 = 4", "÷ 4 = 3", "÷ 6 = 2"]
        for i, txt in enumerate(divs):
            y = cy - 190 + i * 115
            pop = 0 if local_t > i * 0.4 else 80
            draw.rounded_rectangle([190 + pop, y, 890 - pop, y + 88], radius=24, fill=(48, 38, 76), outline=accent, width=5)
            bbox = draw.textbbox((0, 0), f"12 {txt}", font=FONT_SUB)
            draw.text((WIDTH / 2 - (bbox[2] - bbox[0]) / 2, y + 18), f"12 {txt}", font=FONT_SUB, fill=(255, 255, 255))

def wrap_text(text, max_chars=30):
    words = text.split()
    lines, cur = [], []
    for w in words:
        if sum(len(x) for x in cur) + len(cur) + len(w) <= max_chars:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return "\n".join(lines)


def render_video():
    print("1) Generate suara TTS...")
    asyncio.run(generate_tts())

    durations = []
    concat_txt = f"{OUT_DIR}/audio_list.txt"
    with open(concat_txt, "w") as f:
        for s in SCENES:
            p = f"{OUT_DIR}/scene_{s['id']}.mp3"
            durations.append(get_audio_duration(p))
            f.write(f"file '{os.path.abspath(p)}'\n")

    voice_all = f"{OUT_DIR}/voice_all.mp3"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-c", "copy", voice_all
    ], check=True)

    total_dur = sum(durations)
    print(f"Total durasi: {total_dur:.2f} detik")

    bgm_wav = f"{OUT_DIR}/bgm.wav"
    print("2) Generate musik latar (BGM)...")
    generate_bgm(total_dur + 1.0, bgm_wav)

    mixed_audio = f"{OUT_DIR}/mixed.m4a"
    subprocess.run([
        "ffmpeg", "-y", "-i", voice_all, "-i", bgm_wav,
        "-filter_complex", "[0:a]volume=1.0[v];[1:a]volume=0.45[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2[out]",
        "-map", "[out]", "-c:a", "aac", "-b:a", "192k", mixed_audio
    ], check=True)

    print("3) Render frame 2D motion graphics...")
    raw_video = f"{OUT_DIR}/video_raw.mp4"
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{WIDTH}x{HEIGHT}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "22",
        raw_video
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

    global_t = 0.0
    for s, dur in zip(SCENES, durations):
        n_frames = max(1, int(round(dur * FPS)))
        wrapped_cap = wrap_text(s["text"], 30)
        for f_idx in range(n_frames):
            local_t = f_idx / FPS
            t = global_t + local_t
            img = Image.new("RGB", (WIDTH, HEIGHT), s["bg"])
            draw = ImageDraw.Draw(img)

            shake_x = int(math.sin(t * 45) * 8) if (s["id"] == 1 and local_t < 1.2) else 0

            prog_total = min(1.0, t / max(total_dur, 0.1))
            draw.rectangle([0, 0, int(WIDTH * prog_total), 16], fill=s["accent"])

            bbox_h = draw.multiline_bbox((0, 0), s["headline"], font=FONT_TITLE, align="center", spacing=12)
            hw = bbox_h[2] - bbox_h[0]
            draw.multiline_text((WIDTH / 2 - hw / 2 + shake_x, 150), s["headline"], font=FONT_TITLE, fill=s["accent"], align="center", spacing=12)

            draw_visual(draw, s["visual"], s["accent"], t, local_t, dur)
            draw_character(draw, WIDTH // 2 + shake_x, 1210, s["mood"], t)

            draw.rounded_rectangle([70, 1600, WIDTH - 70, 1840], radius=30, fill=(10, 12, 20), outline=s["accent"], width=4)
            bbox_c = draw.multiline_bbox((0, 0), wrapped_cap, font=FONT_SUB, align="center", spacing=8)
            cw, ch = bbox_c[2] - bbox_c[0], bbox_c[3] - bbox_c[1]
            draw.multiline_text((WIDTH / 2 - cw / 2, 1720 - ch / 2), wrapped_cap, font=FONT_SUB, fill=(255, 255, 255), align="center", spacing=8)

            proc.stdin.write(img.tobytes())
        global_t += dur

    proc.stdin.close()
    proc.wait()

    print("4) Gabungkan video + audio...")
    final_mp4 = "output_reels.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-i", raw_video, "-i", mixed_audio,
        "-c:v", "copy", "-c:a", "copy", "-shortest", final_mp4
    ], check=True)
    print(f"SELESAI! File: {final_mp4}")


if __name__ == "__main__":
    render_video()
