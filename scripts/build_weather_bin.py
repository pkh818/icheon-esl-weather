from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
from PIL import Image, ImageDraw, ImageFont

# 경기도 이천시 안흥동 기준 좌표
LAT = 37.2747
LON = 127.4480

W, H = 296, 128
ROOT = Path(__file__).resolve().parent.parent
KST = ZoneInfo("Asia/Seoul")

WMO_TEXT = {
    0: "맑음",
    1: "대체로 맑음",
    2: "구름 조금",
    3: "흐림",
    45: "안개",
    48: "짙은 안개",
    51: "이슬비",
    53: "이슬비",
    55: "강한 이슬비",
    61: "약한 비",
    63: "비",
    65: "강한 비",
    71: "약한 눈",
    73: "눈",
    75: "강한 눈",
    80: "소나기",
    81: "소나기",
    82: "강한 소나기",
    95: "천둥번개",
}

def load_font(size: int):
    candidates = [
        r"C:\Windows\Fonts\malgunbd.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    for p in Path("/usr/share/fonts").rglob("*.ttf"):
        if "Nanum" in p.name:
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()

def fetch_weather(now: datetime):
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={LAT}&longitude={LON}"
        "&hourly=temperature_2m,weather_code"
        "&daily=temperature_2m_max,temperature_2m_min"
        "&timezone=Asia%2FSeoul&forecast_days=1"
    )
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    temps = data["hourly"]["temperature_2m"]
    codes = data["hourly"]["weather_code"]

    t_min = round(data["daily"]["temperature_2m_min"][0])
    t_max = round(data["daily"]["temperature_2m_max"][0])

    # 실행 시점(06/10/16시)을 고려해 다음 갱신 시각(08/12/18시) 기온을 표시
    if now.hour < 9:
        target_h = 8
    elif now.hour < 14:
        target_h = 12
    else:
        target_h = 18

    idx_temp = min(target_h, len(temps) - 1)
    idx_am = min(9, len(codes) - 1)
    idx_pm = min(15, len(codes) - 1)

    t_now = round(temps[idx_temp])
    am_code = codes[idx_am]
    pm_code = codes[idx_pm]

    return target_h, t_min, t_max, t_now, WMO_TEXT.get(am_code, "구름 많음"), WMO_TEXT.get(pm_code, "구름 많음"), am_code, pm_code

def make_messages(now: datetime, t_min: int, t_max: int, am_code: int, pm_code: int):
    if any(c in (61, 63, 65, 80, 81, 82, 95) for c in (am_code, pm_code)):
        summary = "비 소식 있어요! 우산 챙겨요"
    elif any(c in (71, 73, 75) for c in (am_code, pm_code)):
        summary = "눈 소식 있어요! 미끄럼 조심해요"
    elif t_min <= 0:
        summary = "아침엔 영하권 추위, 따뜻하게 입어요"
    elif t_max - t_min >= 8:
        summary = "일교차가 커요, 겉옷 꼭 챙겨요"
    else:
        summary = "무난한 날씨, 기분 좋은 하루 돼요"

    cheers = [
        "지우·나린, 오늘도 화이팅!",
        "지우·나린, 웃음 가득한 하루 보내!",
        "지우야·나린아, 오늘도 반짝이자!",
        "지우·나린, 감기 조심하고 힘내자!",
        "지우·나린, 즐겁게 배우고 놀다 와!",
        "지우야·나린아, 아빠가 항상 응원해!",
        "지우·나린, 서로 다정한 하루 돼요!",
    ]
    cheer = cheers[now.timetuple().tm_yday % len(cheers)]
    return summary, cheer

def draw_dashboard(date_time_text, rest_top_text, am_text, pm_text, temp_text, summary_line, cheer_line):
    img = Image.new("RGB", (W, H), (255, 255, 255))
    draw = ImageDraw.Draw(img)

    f_time = load_font(12)
    f_main = load_font(21)
    f_temp = load_font(34)
    f_sub  = load_font(14)

    x, y = 6, 2
    draw.text((x, y), date_time_text, font=f_time, fill=(255, 0, 0))
    bbox = draw.textbbox((x, y), date_time_text, font=f_time)
    draw.text((bbox[2], y), rest_top_text, font=f_time, fill=(0, 0, 0))

    draw.ellipse((262, 3, 288, 29), fill=(255, 0, 0))
    draw.ellipse((268, 1, 293, 24), fill=(255, 255, 255))
    draw.ellipse((273, 9, 277, 13), fill=(255, 0, 0))

    draw.text((6, 22), f"오전 | {am_text}", font=f_main, fill=(0, 0, 0))
    draw.text((6, 52), f"오후 | {pm_text}", font=f_main, fill=(0, 0, 0))

    draw.text((202, 44), temp_text, font=f_temp, fill=(0, 0, 0))

    draw.line((4, 83, W - 6, 83), fill=(0, 0, 0), width=1)
    draw.text((6, 87), summary_line, font=f_sub, fill=(0, 0, 0))
    draw.text((6, 106), cheer_line, font=f_sub, fill=(255, 0, 0))
    return img

def rgb_to_2bit(r: int, g: int, b: int) -> int:
    # 태그 패널 기준 2bpp 보정: 흰색 -> 1, 노랑 -> 2, 빨강 -> 3, 검정 -> 0
    if r > 180 and g > 180 and b > 180:
        return 1
    if r > 180 and g > 180 and b <= 120:
        return 2
    if r > 180 and g < 100 and b < 100:
        return 3
    return 0

def to_esl_2bpp_buffer(img: Image.Image) -> bytes:
    img = img.convert("RGB").resize((W, H))
    px = img.load()
    buf = bytearray((W * H) // 4)

    for x in range(W):
        for y in range(H):
            mem_x = x
            mem_y = (H - 1) - y
            c = rgb_to_2bit(*px[x, y])
            pixel_idx = mem_x * H + mem_y
            byte_idx = pixel_idx // 4
            shift = (3 - (mem_y & 3)) * 2
            buf[byte_idx] |= (c << shift)
    return bytes(buf)

if __name__ == "__main__":
    now = datetime.now(KST)
    target_h, t_min, t_max, t_now, am_text, pm_text, am_code, pm_code = fetch_weather(now)
    summary, cheer = make_messages(now, t_min, t_max, am_code, pm_code)

    date_time_text = now.strftime(f"%m/%d {target_h:02d}:00")
    rest_top_text = f" 기준 (최저{t_min} / 최고{t_max})"
    temp_text = f"{t_now}°C"

    img = draw_dashboard(date_time_text, rest_top_text, am_text, pm_text, temp_text, summary, cheer)
    img.save(ROOT / "esl_preview.png")

    buf = to_esl_2bpp_buffer(img)
    out_bin = ROOT / "weather.bin"
    out_bin.write_bytes(buf)
    print(f"안흥동 완료 ({target_h:02d}:00 기준): {out_bin} ({len(buf)} bytes)")
