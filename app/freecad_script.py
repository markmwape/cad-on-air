# freecad_script.py
import os
import FreeCAD
import Part
import sys

# Resolve the generated_files directory relative to this script's location
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(BASE_DIR, "generated_files")


def create_cube(length: float, width: float, height: float, filename: str = "cube") -> str:
    """
    Create a box/cube with the given dimensions and save it as an STL file.

    Args:
        length: Length of the box along the X axis.
        width:  Width of the box along the Y axis.
        height: Height of the box along the Z axis.
        filename: Base name (without extension) for the output STL file.

    Returns:
        Absolute path to the saved STL file.
    """
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Create a new FreeCAD document
    doc = FreeCAD.newDocument("CubeDoc")

    # Create the box shape
    box = Part.makeBox(length, width, height)

    # Add shape to document and recompute
    feature = doc.addObject("Part::Feature", "Cube")
    feature.Shape = box
    doc.recompute()

    # Build the output path
    output_path = os.path.join(OUTPUT_DIR, f"{filename}_{length}_{width}_{height}.stl")

    # Export to STL
    box.exportStl(output_path)
    print(f"Cube saved to: {output_path}")

    return output_path


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python freecad_script.py <length> <width> <height> [filename]")
        sys.exit(1)

    length = float(sys.argv[1])
    width  = float(sys.argv[2])
    height = float(sys.argv[3])
    name   = sys.argv[4] if len(sys.argv) > 4 else "cube"

    result = create_cube(length, width, height, name)
    print(f"Done: {result}")

