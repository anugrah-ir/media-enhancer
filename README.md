# Media Enhancer

A web-based media enhancement studio designed to restore and modernize old photos and videos captured on vintage, legacy, or low-resolution cameras—making them look as though they were shot on modern camera hardware.

From classic deterministic image processing algorithms to deep-learning AI models, **Media Enhancer** gives users granular control over every step of the restoration and enhancement pipeline.

---

## Key Features

- **Photo & Video Support**: Upload and enhance legacy still images and video footage from old digital cameras, camcorders, and scanned film.
- **Selectable Enhancement Methods**:
  - **Basic / Classical Algorithms**: Fast, faithful improvements including histogram equalization, bilateral denoising, unsharp masking, deinterlacing, and chromatic aberration correction.
  - **Advanced AI Enhancement**: Deep-learning super-resolution, AI face & detail restoration, neural video frame interpolation, low-light enhancement, and compression artifact removal.
- **Adjustable Enhancement Levels**: Fine-tune processing intensity from subtle restoration (preserving vintage character) to full modern camera reconstruction.
- **Filters & Color Grading**: Apply modern camera color profiles, LUTs, white-balance correction, dynamic range expansion, and creative filters.
- **Fine-Grained Controls**: Customize sharpness, grain reduction, exposure, contrast, saturation, stabilization, and target resolution/frame rate.
- **Interactive Before & After Preview**: Compare original and enhanced media side-by-side or with an interactive split-screen slider in real time.
- **Flexible Export Options**: Download enhanced results in modern high-quality formats, codecs, and resolutions.

---

## Enhancement Pipeline

1. **Upload**: Drag and drop old photos (`JPG`, `PNG`, `WEBP`, `TIFF`) or videos (`MP4`, `MOV`, `AVI`, `MKV`).
2. **Configure**:
   - Choose an **Enhancement Method** (Classical Algorithm, Hybrid, or AI-Powered).
   - Set the **Enhancement Level** (Light, Balanced, Ultra, or Custom sliders).
   - Apply **Filters & Adjustments** (color restoration, tone mapping, sharpening, frame smoothing).
3. **Preview**: Inspect a live preview or sample frame comparison before running full rendering.
4. **Process & Export**: Render the enhanced media and download the modernized output.

---

## Roadmap

- [x] Core web application scaffolding & media upload pipeline
- [x] Interactive side-by-side / slider comparison viewer
- [x] Classical image & video enhancement engine (denoising, sharpening, color correction)
- [x] AI super-resolution & restoration model integration
- [x] Filter presets, LUT support, and custom parameter controls
- [x] Batch processing & queue management for large video files

---

## Getting Started

### Prerequisites

- **Python 3.11+**
- **Node.js 20+**
- **FFmpeg & ffprobe** on `PATH` for video processing (on Windows: `winget install Gyan.FFmpeg`)

### Quick Start (Windows)

```powershell
# 1. Clone the repository
git clone <repository-url>
cd media-enhancer

# 2. Backend setup
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
cd ..

# 3. Frontend setup
cd frontend
npm install
cd ..

# 4. Run both backend (http://127.0.0.1:8000) and frontend (http://localhost:3000)
.\scripts\dev.ps1
```

---

## License

This project is available for personal and educational use. License details to be finalized.
