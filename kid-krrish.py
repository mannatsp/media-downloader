import io
import os
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path
from tkinter import filedialog

print("Checking environment...")

try:
    import customtkinter as ctk
    from PIL import Image
    import imageio_ffmpeg
    import yt_dlp
    print("All modules loaded.")
except Exception as e:
    print(f"\nImport Error: {e}")
    print("Run: python -m pip install customtkinter yt-dlp pillow imageio-ffmpeg")
    input("\nPress Enter to exit...")
    sys.exit(1)

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


def get_default_downloads_path() -> Path:
    return Path.home() / "Downloads"


class MediaDownloader(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("Media Downloader")
        self.geometry("900x760")
        self.minsize(820, 660)

        # Download directory state
        self.download_folder = get_default_downloads_path()
        try:
            self.ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            self.ffmpeg_path = None

        self.last_clipboard = ""
        self.selected_format = ctk.StringVar(value="")
        self.cookie_browser = ctk.StringVar(value="None")
        self.active_url = ""
        self.is_busy = False

        self._setup_ui()
        self.after(1000, self._poll_clipboard)

    def _setup_ui(self):
        # Top Bar
        top = ctk.CTkFrame(self, fg_color="#181a20", corner_radius=10)
        top.pack(fill="x", padx=16, pady=(16, 8))

        ctk.CTkLabel(
            top,
            text="Media Downloader",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#3B82F6",
        ).pack(side="left", padx=16, pady=12)

        # Browser Cookies Selector (Needed for JioHotstar / Auth-required links)
        ctk.CTkOptionMenu(
            top,
            values=["None", "chrome", "edge", "firefox"],
            variable=self.cookie_browser,
            width=110,
            height=30,
        ).pack(side="right", padx=(6, 16), pady=12)

        ctk.CTkLabel(
            top,
            text="Browser Cookies:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#9CA3AF",
        ).pack(side="right", padx=(0, 4), pady=12)

        # Path Management Frame
        path_frame = ctk.CTkFrame(self, corner_radius=10)
        path_frame.pack(fill="x", padx=16, pady=4)

        ctk.CTkLabel(
            path_frame,
            text="Save To:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#9CA3AF",
        ).pack(side="left", padx=(14, 6), pady=10)

        self.path_label = ctk.CTkLabel(
            path_frame,
            text=str(self.download_folder),
            font=ctk.CTkFont(size=12),
            anchor="w",
        )
        self.path_label.pack(side="left", fill="x", expand=True, pady=10)

        ctk.CTkButton(
            path_frame,
            text="Browse...",
            width=90,
            height=30,
            command=self._choose_folder,
        ).pack(side="right", padx=(6, 12), pady=10)

        ctk.CTkButton(
            path_frame,
            text="Open Folder",
            width=95,
            height=30,
            fg_color="#374151",
            hover_color="#4B5563",
            command=self._open_current_folder,
        ).pack(side="right", padx=4, pady=10)

        # URL Input
        url_box = ctk.CTkFrame(self, corner_radius=10)
        url_box.pack(fill="x", padx=16, pady=6)
        self.entry = ctk.CTkEntry(
            url_box,
            placeholder_text=(
                "Paste YouTube, JioHotstar, Instagram, Pinterest, or TikTok link..."
            ),
            height=40,
        )
        self.entry.pack(
            side="left", fill="x", expand=True, padx=(12, 8), pady=12
        )
        self.btn_inspect = ctk.CTkButton(
            url_box,
            text="Inspect Link",
            width=110,
            height=40,
            font=ctk.CTkFont(weight="bold"),
            command=self._inspect_action,
        )
        self.btn_inspect.pack(side="right", padx=(0, 12), pady=12)

        # Meta & Formats Body
        body = ctk.CTkFrame(self, corner_radius=10)
        body.pack(fill="both", expand=True, padx=16, pady=6)

        meta = ctk.CTkFrame(body, fg_color="transparent")
        meta.pack(fill="x", padx=12, pady=12)
        self.thumb = ctk.CTkLabel(
            meta,
            text="",
            width=160,
            height=90,
            fg_color="#111827",
            corner_radius=6,
        )
        self.thumb.pack(side="left", padx=(0, 12))

        meta_info = ctk.CTkFrame(meta, fg_color="transparent")
        meta_info.pack(side="left", fill="both", expand=True)
        self.title_lbl = ctk.CTkLabel(
            meta_info,
            text="Paste a link above to fetch format options.",
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w",
            wraplength=550,
        )
        self.title_lbl.pack(fill="x", pady=(2, 4))
        self.sub_lbl = ctk.CTkLabel(
            meta_info,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="#9CA3AF",
            anchor="w",
        )
        self.sub_lbl.pack(fill="x")

        ctk.CTkLabel(
            body,
            text="Select Format / Quality:",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        ).pack(fill="x", padx=16, pady=(4, 4))
        self.formats_frame = ctk.CTkScrollableFrame(
            body, height=180, corner_radius=6
        )
        self.formats_frame.pack(
            fill="both", expand=True, padx=12, pady=(0, 12)
        )

        # Action & Progress
        bottom = ctk.CTkFrame(self, corner_radius=10)
        bottom.pack(fill="x", padx=16, pady=(6, 16))

        self.btn_download = ctk.CTkButton(
            bottom,
            text="Download",
            height=44,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#10B981",
            hover_color="#059669",
            state="disabled",
            command=self._download_action,
        )
        self.btn_download.pack(fill="x", padx=14, pady=(12, 6))

        self.progress = ctk.CTkProgressBar(bottom)
        self.progress.pack(fill="x", padx=14, pady=4)
        self.progress.set(0)

        self.status = ctk.CTkLabel(
            bottom, text="Ready", font=ctk.CTkFont(size=12), text_color="#9CA3AF"
        )
        self.status.pack(padx=14, pady=(0, 8))

    def _get_base_ydl_opts(self) -> dict:
        """Builds shared yt-dlp options including optional browser cookies."""
        opts = {
            "quiet": True,
            "no_warnings": True,
            "nocheckcertificate": True,
            "geo_bypass": True,
        }
        browser = self.cookie_browser.get()
        if browser and browser != "None":
            opts["cookiesfrombrowser"] = (browser,)
        return opts

    def _choose_folder(self):
        chosen = filedialog.askdirectory(
            initialdir=str(self.download_folder), title="Select Destination Folder"
        )
        if chosen:
            self.download_folder = Path(chosen)
            self.path_label.configure(text=str(self.download_folder))

    def _open_current_folder(self):
        if not self.download_folder.exists():
            self.download_folder.mkdir(parents=True, exist_ok=True)
        webbrowser.open(str(self.download_folder))

    def _poll_clipboard(self):
        try:
            txt = self.clipboard_get().strip()
            if txt != self.last_clipboard:
                self.last_clipboard = txt
                domains = [
                    "youtube.com",
                    "youtu.be",
                    "hotstar.com",
                    "jiohotstar.com",
                    "instagram.com",
                    "pinterest.com",
                    "tiktok.com",
                    "x.com",
                ]
                if any(d in txt.lower() for d in domains):
                    self.entry.delete(0, "end")
                    self.entry.insert(0, txt)
                    self._start_inspect(txt)
        except Exception:
            pass
        self.after(1500, self._poll_clipboard)

    def _inspect_action(self):
        url = self.entry.get().strip()
        if url:
            self._start_inspect(url)

    def _start_inspect(self, url: str):
        if self.is_busy:
            return
        self.is_busy = True
        self.active_url = url
        self.btn_inspect.configure(state="disabled", text="Inspecting...")
        self.status.configure(
            text="Reading manifest and formats...", text_color="#9CA3AF"
        )
        for w in self.formats_frame.winfo_children():
            w.destroy()
        self.btn_download.configure(state="disabled")

        threading.Thread(
            target=self._fetch_metadata, args=(url,), daemon=True
        ).start()

    def _fetch_metadata(self, url: str):
        opts = self._get_base_ydl_opts()
        opts["skip_download"] = True
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
            self.after(0, self._show_meta, info)
        except Exception as e:
            err_str = str(e)
            if "drm" in err_str.lower():
                msg = "DRM Protected: JioHotstar Widevine streams cannot be downloaded by yt-dlp."
            else:
                msg = f"Fetch error: {err_str[:80]}"
            self.after(0, self._on_err, msg)

    def _show_meta(self, info: dict):
        self.is_busy = False
        self.btn_inspect.configure(state="normal", text="Inspect Link")

        title = info.get("title", "Unknown Title")
        dur = info.get("duration") or 0
        mins, secs = divmod(dur, 60)
        self.title_lbl.configure(text=title)
        self.sub_lbl.configure(text=f"Duration: {int(mins)}m {int(secs)}s")

        t_url = info.get("thumbnail")
        if t_url:
            threading.Thread(
                target=self._get_thumb, args=(t_url,), daemon=True
            ).start()

        options = self._build_options(info.get("formats", []))
        for opt in options:
            rb = ctk.CTkRadioButton(
                self.formats_frame,
                text=opt["text"],
                variable=self.selected_format,
                value=opt["val"],
            )
            rb.pack(fill="x", padx=8, pady=5, anchor="w")

        if options:
            self.selected_format.set(options[0]["val"])
            self.btn_download.configure(state="normal")
            self.status.configure(
                text="Select format and click Download.", text_color="#9CA3AF"
            )

    def _get_thumb(self, url: str):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req) as resp:
                data = resp.read()
            img = Image.open(io.BytesIO(data)).resize(
                (160, 90), Image.Resampling.LANCZOS
            )
            ctk_img = ctk.CTkImage(
                light_image=img, dark_image=img, size=(160, 90)
            )
            self.after(0, lambda: self.thumb.configure(image=ctk_img, text=""))
        except Exception:
            pass

    def _build_options(self, formats: list) -> list:
        opts = []
        seen = set()
        resolutions = [
            (2160, "4K Ultra HD"),
            (1440, "2K Quad HD"),
            (1080, "1080p Full HD"),
            (720, "720p HD"),
            (480, "480p SD"),
        ]
        for h, label in resolutions:
            for f in formats:
                if (
                    f.get("height") == h
                    and f.get("vcodec") != "none"
                    and h not in seen
                ):
                    opts.append({
                        "text": f"Video: {label} (MP4)",
                        "val": f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best",
                    })
                    seen.add(h)
                    break
        if not opts:
            opts.append({
                "text": "Video: Best Quality (MP4)",
                "val": "bestvideo+bestaudio/best",
            })
        opts.append({"text": "Audio: 320kbps MP3", "val": "AUDIO_MP3"})
        opts.append({"text": "Audio: M4A Audio", "val": "AUDIO_M4A"})
        return opts

    def _download_action(self):
        if self.is_busy:
            return
        self.is_busy = True
        self.btn_download.configure(state="disabled", text="Downloading...")
        self.progress.set(0)

        val = self.selected_format.get()
        threading.Thread(
            target=self._run_download, args=(self.active_url, val), daemon=True
        ).start()

    def _run_download(self, url: str, format_val: str):
        is_audio = format_val.startswith("AUDIO_")
        target_path = str(self.download_folder / "%(title)s.%(ext)s")

        postprocessors = []
        if is_audio:
            codec = "mp3" if format_val == "AUDIO_MP3" else "m4a"
            postprocessors.append(
                {"key": "FFmpegExtractAudio", "preferredcodec": codec}
            )
            fmt_spec = "bestaudio/best"
        else:
            postprocessors.append(
                {"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}
            )
            fmt_spec = format_val

        ydl_opts = self._get_base_ydl_opts()
        ydl_opts.update({
            "format": fmt_spec,
            "outtmpl": target_path,
            "postprocessors": postprocessors,
            "progress_hooks": [self._progress_hook],
        })
        if self.ffmpeg_path:
            ydl_opts["ffmpeg_location"] = self.ffmpeg_path

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            self.after(
                0, self._done, True, f"Saved to: {self.download_folder.name}/"
            )
        except Exception as e:
            err_str = str(e)
            if "drm" in err_str.lower():
                msg = "Failed: Video is DRM protected."
            else:
                msg = f"Failed: {err_str[:70]}"
            self.after(0, self._done, False, msg)

    def _progress_hook(self, d: dict):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            curr = d.get("downloaded_bytes", 0)
            pct = (curr / total) if total > 0 else 0
            self.after(0, lambda: self.progress.set(pct))
            self.after(
                0,
                lambda: self.status.configure(
                    text=f"Downloading: {int(pct * 100)}%"
                ),
            )
        elif d["status"] == "finished":
            self.after(0, lambda: self.status.configure(text="Muxing streams..."))

    def _on_err(self, msg: str):
        self.is_busy = False
        self.btn_inspect.configure(state="normal", text="Inspect Link")
        self.status.configure(text=msg, text_color="#EF4444")

    def _done(self, success: bool, msg: str):
        self.is_busy = False
        self.btn_download.configure(state="normal", text="Download")
        self.progress.set(1.0 if success else 0)
        self.status.configure(
            text=msg, text_color="#10B981" if success else "#EF4444"
        )


if __name__ == "__main__":
    app = MediaDownloader()
    app.mainloop()