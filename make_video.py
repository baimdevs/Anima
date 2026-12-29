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
ASSETS_DIR = "assets"
OUT_DIR = "build_tmp"
os.makedirs(OUT_DIR, exist_ok=True)

SCENES = [
    {
        "id": 1,
        "text": "Pernah kepikiran nggak, kenapa setahun cuma ada 12 bulan? Kenapa nggak 10 biar gampang diitung, atau 13 biar dapet gaji lebih banyak?",
        "headline": "KENAPA CUMA\n12 BULAN?!",
        "char": "frieren_bingung.png",
        "visual": "hook_numbers",
        "accent": (255, 196, 61),
    },
    {
        "id": 2,
        "text": "Ternyata, dulu banget orang Romawi itu cuma punya 10 bulan dalam setahun! Mulai dari Maret sampai Desember. Januari dan Februari? Nggak ada.",
        "headline": "DULU CUMA\n10 BULAN!",
        "char": "frieren_kaget.png",
        "visual": "roman_cal",
        "accent": (255, 99, 71),
    },
    {
        "id": 3,
        "text": "Nah, kenapa akhirnya jadi 12? Jawabannya ada di langit. Dalam sekali putaran Bumi mengelilingi Matahari, Bulan itu menyelesaikan sekitar 12 kali siklus purnama.",
        "headline": "12 SIKLUS\nPURNAMA",
        "char": "frieren_nunjuk.png",
        "visual": "orbit",
        "accent": (56, 189, 248),
    },
    {
        "id": 4,
        "text": "Karena 10 bulan bikin kalender makin meleset dari musim panen, raja Romawi akhirnya nambahin Januari dan Februari biar sinkron sama siklus alam.",
        "headline": "+ JANUARI &\nFEBRUARI",
        "char": "frieren_nunjuk.png",
        "visual": "add_months",
        "accent": (52, 211, 153),
    },
    {
        "id": 5,
        "text": "Uniknya lagi, angka 12 itu bisa dibagi 2, 3, 4, dan 6. Jadi jauh lebih enak dipakai buat membagi musim dan jadwal kerja.",
        "headline": "12 / 2, 3, 4, 6\nPAS BANGET!",
        "char": "frieren_nunjuk.png",
        "visual": "division",
        "accent": (167, 139, 250),
    },
    {
        "id": 6,
        "text": "Menurut kamu, mending setahun tetep 12 bulan, atau diubah jadi 13 bulan biar tiap bulan pas 28 hari? Tulis di komentar!",
        "headline": "12 BULAN ATAU\n13 BULAN?",
        "char": "frieren_bingung.png",
        "visual": "cta",
        "accent": (251, 146, 60),
    },
]


def get_font(size):
    candidates = [
        os.path.join(ASSETS_DIR, "Poppins-Bold.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


FONT_TITLE = get_font(86)
FONT_SUB = get_font(42)
FONT_BIG = get_font(112)
FONT_CARD = get_font(40)


def load_assets():
    bg_path = os.path.join(ASSETS_DIR, "bg_reels.jpg")
    if os.path.exists(bg_path):
        bg = Image.open(bg_path).convert("RGBA").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    else:
        bg = Image.new("RGBA", (WIDTH, HEIGHT), (18, 22, 36, 255))

    chars = {}
    for name in ("frieren_bingung.png", "frieren_kaget.png", "frieren_nunjuk.png"):
        p = os.path.join(ASSETS_DIR, name)
        if os.path.exists(p):
            im = Image.open(p).convert("RGBA")
            im.thumbnail((560, 560), Image.Resampling.LANCZOS)
            chars[name] = im
    return bg, chars


# ================= 1. PIPER TTS (OFFLINE) =================
def generate_tts():
    for s in SCENES:
        out_wav = f"{OUT_DIR}/scene_{s['id']}.wav"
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


# ================= 2. BGM (FILE ASLI ATAU PROSEDURAL) =================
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


# ================= 3. VISUAL MOTION GRAPHICS =================
def draw_visual(draw, visual, accent, t, local_t, dur):
    prog = min(1.0, local_t / max(dur, 0.1))
    cy = 670

    if visual == "hook_numbers":
        nums = [("10?", 250, (255, 100, 100)), ("12!", 540, accent), ("13?", 830, (125, 211, 252))]
        for label, x, col in nums:
            scale_y = int(math.sin(t * 6 + x) * 16)
            draw.rounded_rectangle(
                [x - 118, cy - 108 + scale_y, x + 118, cy + 108 + scale_y],
                radius=34, fill=(24, 30, 50, 225), outline=col, width=7
            )
            bbox = draw.textbbox((0, 0), label, font=FONT_BIG)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            draw.text((x - tw / 2, cy - th / 2 + scale_y - 12), label, font=FONT_BIG, fill=col)

    elif visual == "roman_cal":
        cols = 5
        w_box, h_box, gap = 152, 132, 22
        start_x = (WIDTH - (cols * w_box + (cols - 1) * gap)) // 2
        start_y = cy - 140
        for i in range(10):
            r, c = divmod(i, cols)
            x0 = start_x + c * (w_box + gap)
            y0 = start_y + r * (h_box + gap)
            active = i < int(prog * 14)
            fill_c = accent if active else (42, 34, 52, 220)
            draw.rounded_rectangle([x0, y0, x0 + w_box, y0 + h_box], radius=22, fill=fill_c, outline=(255, 255, 255, 80), width=3)
            txt = str(i + 1)
            bbox = draw.textbbox((0, 0), txt, font=FONT_CARD)
            draw.text(
                (x0 + (w_box - (bbox[2] - bbox[0])) / 2, y0 + 38),
                txt, font=FONT_CARD, fill=(15, 23, 42) if active else (235, 235, 245)
            )

    elif visual == "orbit":
        cx = WIDTH // 2
        draw.ellipse([cx - 66, cy - 66, cx + 66, cy + 66], fill=(255, 204, 51))
        r_earth = 225
        draw.ellipse([cx - r_earth, cy - r_earth, cx + r_earth, cy + r_earth], outline=(148, 163, 184, 180), width=4)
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
            x = 315 + i * 450
            y = cy + (slide if i == 0 else -slide)
            draw.rounded_rectangle([x - 165, y - 102, x + 165, y + 102], radius=34, fill=col)
            bbox = draw.textbbox((0, 0), name, font=FONT_BIG)
            draw.text((x - (bbox[2] - bbox[0]) / 2, y - 62), name, font=FONT_BIG, fill=(15, 23, 42))

    elif visual == "division":
        divs = ["12 / 2 = 6", "12 / 3 = 4", "12 / 4 = 3", "12 / 6 = 2"]
        for i, label in enumerate(divs):
            y = cy - 190 + i * 110
            pop = 0 if local_t > i * 0.4 else 80
            draw.rounded_rectangle([190 + pop, y, 890 - pop, y + 86], radius=24, fill=(38, 30, 64, 230), outline=accent, width=5)
            bbox = draw.textbbox((0, 0), label, font=FONT_SUB)
            tw = bbox[2] - bbox[0]
            draw.text((WIDTH / 2 - tw / 2, y + 16), label, font=FONT_SUB, fill=(255, 255, 255))

    elif visual == "cta":
        draw.rounded_rectangle([130, cy - 110, 950, cy + 110], radius=38, fill=(24, 30, 48, 230), outline=accent, width=7)
        label = "KOMEN DI BAWAH!"
        bbox = draw.textbbox((0, 0), label, font=FONT_SUB)
        draw.text((WIDTH / 2 - (bbox[2] - bbox[0]) / 2, cy - 26), label, font=FONT_SUB, fill=accent)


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

    custom_bgm = os.path.join(ASSETS_DIR, "bgm.mp3")
    if os.path.exists(custom_bgm):
        bgm_input = custom_bgm
        print("2) Memakai BGM dari assets/bgm.mp3")
    else:
        bgm_input = f"{OUT_DIR}/bgm.wav"
        print("2) Generate musik latar (BGM prosedural)...")
        generate_bgm(total_dur + 1.0, bgm_input)

    mixed_audio = f"{OUT_DIR}/mixed.m4a"
    subprocess.run([
        "ffmpeg", "-y", "-i", voice_all, "-i", bgm_input,
        "-filter_complex", "[0:a]volume=1.0[v];[1:a]volume=0.35[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2[out]",
        "-map", "[out]", "-c:a", "aac", "-b:a", "192k", mixed_audio
    ], check=True)

    print("3) Render frame dengan aset Frieren & background...")
    bg_img, chars = load_assets()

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
        char_img = chars.get(s["char"])
        for f_idx in range(n_frames):
            local_t = f_idx / FPS
            t = global_t + local_t
            frame = bg_img.copy()
            overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
            draw = ImageDraw.Draw(overlay)

            shake_x = int(math.sin(t * 45) * 8) if (s["id"] == 1 and local_t < 1.2) else 0

            # Progress bar atas
            prog_total = min(1.0, t / max(total_dur, 0.1))
            draw.rectangle([0, 0, int(WIDTH * prog_total), 16], fill=s["accent"])

            # Headline besar + drop shadow
            bbox_h = draw.multiline_textbbox((0, 0), s["headline"], font=FONT_TITLE, align="center", spacing=12)
            hw = bbox_h[2] - bbox_h[0]
            hx = WIDTH / 2 - hw / 2 + shake_x
            draw.multiline_text((hx + 5, 145 + 5), s["headline"], font=FONT_TITLE, fill=(0, 0, 0, 170), align="center", spacing=12)
            draw.multiline_text((hx, 145), s["headline"], font=FONT_TITLE, fill=s["accent"], align="center", spacing=12)

            # Visual motion graphic tengah
            draw_visual(draw, s["visual"], s["accent"], t, local_t, dur)

            # Karakter Frieren dengan animasi bobbing halus
            if char_img is not None:
                bob = int(math.sin(t * 4.5) * 12)
                cx = (WIDTH - char_img.width) // 2 + shake_x
                cy = 1000 + bob
                overlay.alpha_composite(char_img, (cx, cy))

            # Kotak caption bawah
            draw.rounded_rectangle([65, 1590, WIDTH - 65, 1835], radius=30, fill=(10, 14, 24, 225), outline=s["accent"], width=4)
            bbox_c = draw.multiline_textbbox((0, 0), wrapped_cap, font=FONT_SUB, align="center", spacing=8)
            cw, ch = bbox_c[2] - bbox_c[0], bbox_c[3] - bbox_c[1]
            draw.multiline_text((WIDTH / 2 - cw / 2, 1712 - ch / 2), wrapped_cap, font=FONT_SUB, fill=(255, 255, 255), align="center", spacing=8)

            frame = Image.alpha_composite(frame, overlay).convert("RGB")
            proc.stdin.write(frame.tobytes())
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
