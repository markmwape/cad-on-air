# freecad_script.py
import FreeCAD
import Part
import sys

def create_cube(size):
    # Create a new FreeCAD document
    doc = FreeCAD.newDocument()

    # Create a cube with the given size
    cube = Part.makeBox(size, size, size)
    
    # Show the cube in the document
    Part.show(cube)
    
    # Recompute the document to apply changes
    doc.recompute()

    # Return the document's filename (for saving the file)
    output_path = "/path/to/save/cube.FCStd"
    doc.saveAs(output_path)

    return output_path

if __name__ == "__main__":
    size = int(sys.argv[1])  # Accept size as command line argument
    output = create_cube(size)
    print(f"Cube created and saved to {output}")
