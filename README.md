# CAD on AIR

A FastAPI backend that generates CAD models on-the-fly using **FreeCAD** and serves them as downloadable files (STL, STEP, OBJ, IGES, BREP, or FCStd).

---

## Project Structure

```
CAD on AIR/
├── app/
│   ├── main.py              # FastAPI application (main entry point)
│   └── freecad_script.py    # Standalone cube-creation helper script
├── generated_files/         # Output directory for generated CAD files (git-ignored)
├── stl_files/               # Sample STL assets
├── requirements.txt         # Python dependencies
└── README.md
```

---

## Prerequisites

| Requirement | Version |
|-------------|---------|
| Python      | 3.10+   |
| FreeCAD     | 0.21+   |

### Install FreeCAD (macOS)

```bash
brew install --cask freecad
```

FreeCAD ships its own Python interpreter. To use its modules (`FreeCAD`, `Part`, etc.) you must run the API **inside** FreeCAD's Python environment.

---

## Setup

```bash
# 1. Clone the repo
git clone https://github.com/markmwape/cad-on-air.git
cd cad-on-air

# 2. Create and activate a virtual environment (optional but recommended)
python3 -m venv .venv
source .venv/bin/activate

# 3. Install Python dependencies
pip install -r requirements.txt
```

---

## Running the API

### Using FreeCAD's built-in Python (recommended)

```bash
/Applications/FreeCAD.app/Contents/MacOS/FreeCADCmd -c "
import subprocess, sys
subprocess.run([sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', '8000'])
"
```

### Direct run (if FreeCAD Python is on your PATH)

```bash
cd "CAD on AIR"
python app/main.py
```

The API will be available at: **http://localhost:8000**

Interactive docs: **http://localhost:8000/docs**

---

## API Endpoints

### `POST /generate-cad/`
Generate a CAD file from a FreeCAD Python command.

**Request body:**
```json
{
  "command": "shape = Part.makeBox(10, 10, 10)",
  "output_format": "stl",
  "filename": "my_box",
  "debug_mode": false
}
```

**Supported formats:** `stl`, `step`, `obj`, `iges`, `brep`, `fcstd`

**Response:** The generated CAD file as a download.

---

### `GET /health`
Returns the API status and FreeCAD version.

```json
{ "status": "healthy", "freecad_version": ["0", "21", "2", "..."] }
```

---

### `GET /test-shape/{shape_type}`
Quickly test shape creation.

**Supported types:** `box`, `cylinder`, `sphere`, `cone`, `torus`, `compound`

```bash
curl http://localhost:8000/test-shape/box
```

---

## Standalone Script

To generate a box/cube directly from the command line:

```bash
python app/freecad_script.py <length> <width> <height> [filename]
# Example:
python app/freecad_script.py 10 5 3 my_cube
# Output: generated_files/my_cube_10.0_5.0_3.0.stl
```

---

## Example: Generate a Cylinder via API

```bash
curl -X POST http://localhost:8000/generate-cad/ \
  -H "Content-Type: application/json" \
  -d '{
    "command": "shape = Part.makeCylinder(5, 20)",
    "output_format": "stl",
    "filename": "cylinder_5x20"
  }' \
  --output cylinder_5x20.stl
```

---

## License

MIT
