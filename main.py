import glob
import os
import shutil
import tempfile
from urllib.parse import urlparse

from flask import Flask, abort, after_this_request, render_template_string, request, send_file
import yt_dlp


app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Кадр — скачать видео</title>

    <style>
        :root {
            --bg: #090b10;
            --card: rgba(22, 25, 36, 0.86);
            --border: rgba(255, 255, 255, 0.11);
            --text: #f5f7fb;
            --muted: #969dac;
            --purple: #a78bfa;
            --blue: #7dd3fc;
        }

        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            min-height: 100vh;
            color: var(--text);
            font-family: Inter, Arial, sans-serif;
            background:
                radial-gradient(circle at 15% 10%, rgba(124, 58, 237, .24), transparent 30%),
                radial-gradient(circle at 85% 80%, rgba(14, 165, 233, .18), transparent 30%),
                var(--bg);
        }

        .container {
            width: min(1050px, calc(100% - 32px));
            margin: 0 auto;
        }

        header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 24px 0;
        }

        .logo {
            display: flex;
            align-items: center;
            gap: 10px;
            font-size: 21px;
            font-weight: 800;
        }

        .logo-icon {
            display: grid;
            place-items: center;
            width: 40px;
            height: 40px;
            border-radius: 14px;
            color: #10121b;
            background: linear-gradient(135deg, var(--purple), var(--blue));
        }

        .header-text {
            color: var(--muted);
            font-size: 13px;
        }

        main {
            padding: 70px 0 80px;
        }

        .hero {
            max-width: 720px;
            margin: 0 auto 35px;
            text-align: center;
        }

        .badge {
            display: inline-block;
            padding: 8px 13px;
            color: #ddd2ff;
            border: 1px solid var(--border);
            border-radius: 999px;
            background: rgba(255, 255, 255, .04);
            font-size: 12px;
            letter-spacing: .05em;
        }

        h1 {
            margin: 20px 0 14px;
            font-size: clamp(40px, 7vw, 70px);
            line-height: 1.02;
            letter-spacing: -0.06em;
        }

        h1 span {
            color: transparent;
            background: linear-gradient(90deg, #c4b5fd, #7dd3fc);
            background-clip: text;
            -webkit-background-clip: text;
        }

        .hero p {
            margin: 0;
            color: var(--muted);
            font-size: 17px;
        }

        .card {
            max-width: 760px;
            margin: 0 auto;
            padding: 25px;
            border: 1px solid var(--border);
            border-radius: 25px;
            background: var(--card);
            box-shadow: 0 25px 80px rgba(0, 0, 0, .3);
            backdrop-filter: blur(16px);
        }

        label,
        .field-title {
            display: block;
            margin-bottom: 10px;
            font-size: 13px;
            font-weight: 700;
        }

        input {
            width: 100%;
            height: 58px;
            padding: 0 17px;
            color: var(--text);
            outline: none;
            border: 1px solid var(--border);
            border-radius: 14px;
            background: rgba(5, 7, 12, .75);
            font-size: 15px;
            transition: .2s;
        }

        input:focus {
            border-color: var(--purple);
            box-shadow: 0 0 0 4px rgba(167, 139, 250, .12);
        }

        input::placeholder {
            color: #747b8c;
        }

        .field-title {
            margin-top: 23px;
        }

        .qualities {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 10px;
        }

        .quality {
            padding: 14px 10px;
            color: var(--text);
            text-align: left;
            border: 1px solid var(--border);
            border-radius: 13px;
            background: rgba(255, 255, 255, .035);
            cursor: pointer;
            transition: .2s;
        }

        .quality:hover {
            border-color: var(--purple);
            transform: translateY(-1px);
        }

        .quality.selected {
            border-color: var(--purple);
            background: rgba(139, 92, 246, .16);
            box-shadow: inset 0 0 0 1px rgba(167, 139, 250, .2);
        }

        .quality strong {
            display: block;
            font-size: 14px;
        }

        .quality small {
            color: var(--muted);
            font-size: 11px;
        }

        .download {
            width: 100%;
            height: 55px;
            margin-top: 21px;
            border: 0;
            border-radius: 14px;
            color: #11121a;
            background: linear-gradient(100deg, #c4b5fd, #7dd3fc);
            font-size: 15px;
            font-weight: 800;
            cursor: pointer;
            transition: .2s;
        }

        .download:hover {
            filter: brightness(1.08);
            transform: translateY(-1px);
        }

        .download:disabled {
            cursor: wait;
            opacity: .65;
        }

        .message {
            display: none;
            margin-top: 14px;
            padding: 12px 14px;
            color: #ddd6fe;
            border: 1px solid rgba(167, 139, 250, .3);
            border-radius: 12px;
            background: rgba(139, 92, 246, .12);
            font-size: 13px;
        }

        .message.visible {
            display: block;
        }

        .platforms {
            display: flex;
            flex-wrap: wrap;
            justify-content: center;
            gap: 10px;
            margin-top: 24px;
        }

        .platform {
            padding: 8px 13px;
            color: #c2c6d2;
            border: 1px solid var(--border);
            border-radius: 999px;
            background: rgba(255, 255, 255, .03);
            font-size: 12px;
        }

        .features {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 14px;
            max-width: 900px;
            margin: 50px auto 0;
        }

        .feature {
            padding: 20px;
            border: 1px solid var(--border);
            border-radius: 17px;
            background: rgba(255, 255, 255, .025);
        }

        .feature-icon {
            margin-bottom: 12px;
            font-size: 22px;
        }

        .feature strong {
            display: block;
            margin-bottom: 5px;
            font-size: 14px;
        }

        .feature p {
            margin: 0;
            color: var(--muted);
            font-size: 12px;
        }

        footer {
            padding: 20px 0 30px;
            color: #777e8e;
            text-align: center;
            font-size: 12px;
        }

        @media (max-width: 650px) {
            main {
                padding-top: 40px;
            }

            .header-text {
                display: none;
            }

            .card {
                padding: 17px;
            }

            .qualities {
                grid-template-columns: repeat(2, 1fr);
            }

            .features {
                grid-template-columns: 1fr;
                margin-top: 32px;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div class="logo">
                <div class="logo-icon">▶</div>
                кадр
            </div>

            <div class="header-text">
                Видео для просмотра без интернета
            </div>
        </header>

        <main>
            <section class="hero">
                <div class="badge">СКАЧИВАНИЕ ВИДЕО</div>

                <h1>
                    Сохрани свой <span>момент</span>
                </h1>

                <p>
                    Вставь ссылку, выбери качество и скачай видео для просмотра в самолёте.
                </p>
            </section>

            <section class="card">
                <form method="POST" action="/download" id="download-form">
                    <label for="url">Ссылка на видео</label>

                    <input
                        id="url"
                        name="url"
                        type="url"
                        placeholder="https://youtube.com/watch?v=..."
                        required
                    >

                    <div class="field-title">Качество видео</div>

                    <div class="qualities">
                        <button type="button" class="quality" data-value="360">
                            <strong>360p</strong>
                            <small>Экономно</small>
                        </button>

                        <button type="button" class="quality" data-value="480">
                            <strong>480p</strong>
                            <small>Стандарт</small>
                        </button>

                        <button type="button" class="quality selected" data-value="720">
                            <strong>720p HD</strong>
                            <small>Рекомендуем</small>
                        </button>

                        <button type="button" class="quality" data-value="1080">
                            <strong>1080p</strong>
                            <small>Высокое качество</small>
                        </button>
                    </div>

                    <input type="hidden" name="quality" id="quality" value="720">

                    <button class="download" type="submit" id="download-button">
                        ↓ &nbsp; Скачать видео
                    </button>

                    {% if error %}
                        <div class="message visible">{{ error }}</div>
                    {% endif %}
                </form>
            </section>

            <div class="platforms">
                <span class="platform">YouTube</span>
                <span class="platform">TikTok</span>
                <span class="platform">Instagram</span>
                <span class="platform">Vimeo</span>
                <span class="platform">И другие</span>
            </div>

            <section class="features">
                <article class="feature">
                    <div class="feature-icon">⚡</div>
                    <strong>Быстрая загрузка</strong>
                    <p>Видео подготавливается на сервере и сразу отправляется в браузер.</p>
                </article>

                <article class="feature">
                    <div class="feature-icon">🎞️</div>
                    <strong>Выбор качества</strong>
                    <p>Доступны варианты от 360p до Full HD 1080p.</p>
                </article>

                <article class="feature">
                    <div class="feature-icon">✈️</div>
                    <strong>Для самолёта</strong>
                    <p>Скачай ролик заранее и смотри его без подключения к интернету.</p>
                </article>
            </section>
        </main>

        <footer>
            Скачивай материалы только при наличии разрешения на их использование.
        </footer>
    </div>

    <script>
        const buttons = document.querySelectorAll(".quality");
        const qualityInput = document.querySelector("#quality");
        const form = document.querySelector("#download-form");
        const downloadButton = document.querySelector("#download-button");

        buttons.forEach((button) => {
            button.addEventListener("click", () => {
                buttons.forEach((item) => item.classList.remove("selected"));
                button.classList.add("selected");
                qualityInput.value = button.dataset.value;
            });
        });

        form.addEventListener("submit", () => {
            downloadButton.disabled = true;
            downloadButton.textContent = "Подготавливаем видео...";
        });
    </script>
</body>
</html>
"""


def is_valid_url(value: str) -> bool:
    """Проверяет, что введена обычная HTTP-ссылка."""
    try:
        parsed = urlparse(value)
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except ValueError:
        return False


def find_ffmpeg_location():
    """Ищет папку с ffmpeg, чтобы не зависеть от PATH процесса."""
    candidates = [
        shutil.which("ffmpeg"),
        r"C:\ffmpeg\bin\ffmpeg.exe",
    ]

    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return os.path.dirname(candidate)

    return None


@app.get("/")
def index():
    return render_template_string(HTML)


@app.post("/download")
def download():
    video_url = request.form.get("url", "").strip()
    quality = request.form.get("quality", "720").strip()

    allowed_qualities = {"360", "480", "720", "1080"}

    if not is_valid_url(video_url):
        return render_template_string(
            HTML,
            error="Вставь корректную ссылку на видео."
        ), 400

    if quality not in allowed_qualities:
        quality = "720"

    work_dir = tempfile.mkdtemp(prefix="video_download_")

    # Сначала пытаемся скачать отдельные дорожки видео и звука,
    # после чего FFmpeg объединит их в MP4.
    format_selector = (
        f"bestvideo[height<={quality}][ext=mp4]+"
        f"bestaudio[ext=m4a]/"
        f"best[height<={quality}][ext=mp4]/"
        f"best[height<={quality}]"
    )

    options = {
        "format": format_selector,
        "outtmpl": os.path.join(work_dir, "%(title).120s.%(ext)s"),
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "restrictfilenames": True,
        "postprocessors": [
            {
                "key": "FFmpegVideoConvertor",
                "preferedformat": "mp4",
            }
        ],
    }

    ffmpeg_location = find_ffmpeg_location()
    if ffmpeg_location:
        options["ffmpeg_location"] = ffmpeg_location

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            ydl.download([video_url])

        # Ищем готовый файл после обработки FFmpeg.
        files = []
        for path in glob.glob(os.path.join(work_dir, "*")):
            if os.path.isfile(path):
                files.append(path)

        if not files:
            raise RuntimeError("Скачанный файл не найден.")

        # Предпочитаем MP4.
        mp4_files = [
            path for path in files
            if path.lower().endswith(".mp4")
        ]

        file_path = mp4_files[0] if mp4_files else files[0]
        download_name = os.path.basename(file_path)

        response = send_file(
            file_path,
            as_attachment=True,
            download_name=download_name,
            mimetype="video/mp4"
        )

        # Удаляем временный файл после отправки ответа.
        response.call_on_close(lambda: shutil.rmtree(work_dir, ignore_errors=True))

        return response

    except Exception as error:
        shutil.rmtree(work_dir, ignore_errors=True)

        return render_template_string(
            HTML,
            error=f"Не удалось скачать видео: {error}"
        ), 500


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )