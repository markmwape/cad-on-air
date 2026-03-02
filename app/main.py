import os
import sys
import traceback
from typing import Optional, Dict, Any, List

# Resolve paths relative to this file so the app works from any working directory
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(BASE_DIR, "generated_files")
os.makedirs(OUTPUT_DIR, exist_ok=True)

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

# Initialize FreeCAD more carefully
print("Attempting to initialize FreeCAD...")
try:
    import FreeCAD
    # Check how FreeCAD is exposing its functionality
    if hasattr(FreeCAD, 'App'):
        App = FreeCAD.App
        print("FreeCAD.App found!")
    else:
        # In some installations, FreeCAD itself acts as the App module
        App = FreeCAD
        print("Using FreeCAD as App")
    
    import Part
    
    # Create a document - this is crucial for many operations
    try:
        doc = App.newDocument("CADonAIR")
        print("Document created successfully")
    except AttributeError:
        print("Warning: Could not create document, some functionality may be limited")
        doc = None
        
    print("FreeCAD initialized successfully")
except ImportError as e:
    print(f"Error importing FreeCAD: {e}")
    sys.exit(1)

app = FastAPI(title="CAD on AIR API", description="Generate CAD models using FreeCAD")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Define the request body models
class ShapeRequest(BaseModel):
    command: str  # FreeCAD command as a string
    output_format: str = "stl"  # Default output format
    filename: str = "generated_model"  # Default filename
    debug_mode: bool = False  # Option to enable additional debugging information

# Define supported file formats
SUPPORTED_FORMATS = {
    "stl": {"extension": ".stl", "media_type": "application/octet-stream"},
    "step": {"extension": ".step", "media_type": "application/octet-stream"}, 
    "obj": {"extension": ".obj", "media_type": "application/octet-stream"},
    "iges": {"extension": ".iges", "media_type": "application/octet-stream"},
    "brep": {"extension": ".brep", "media_type": "application/octet-stream"},
    "fcstd": {"extension": ".FCStd", "media_type": "application/octet-stream"}  # Added FreeCAD native format
}

# Enhanced helper function to find shape in the environment
def find_shape_in_env(local_env, debug=False):
    """Find the most likely shape object in the environment with enhanced detection."""
    if debug:
        print("\n----- Shape Detection Debug Info -----")
        print("Variables in environment:")
        for key, value in local_env.items():
            if key not in ["FreeCAD", "Part", "App", "doc", "Draft", "BOPTools", "PartDesign", "Mesh", "Drawing"]:
                print(f"  {key}: {type(value)}")
    
    # First, look for shape variables with standard names
    common_names = ["shape", "part", "body", "model", "result", 
                   "fusedShape", "cutShape", "blade", "gear", "object",
                   "cylinder", "box", "sphere", "cone", "torus", 
                   "final_shape", "finalShape", "compound", "solid"]
    
    for name in common_names:
        if name in local_env:
            if hasattr(local_env[name], "Shape"):
                print(f"Found shape via '{name}.Shape'")
                return local_env[name].Shape
            elif isinstance(local_env[name], Part.Shape):
                print(f"Found shape via '{name}' directly")
                return local_env[name]
    
    # Look for any object that has a Shape attribute
    for name, obj in local_env.items():
        if hasattr(obj, "Shape") and isinstance(obj.Shape, Part.Shape):
            print(f"Found shape via '{name}.Shape' (general search)")
            return obj.Shape
    
    # Look for any Part.Shape object
    for name, obj in local_env.items():
        if isinstance(obj, Part.Shape):
            print(f"Found shape via '{name}' directly (general search)")
            return obj
    
    # Enhanced detection for compound shapes
    for name, obj in local_env.items():
        # Check for compound shapes or lists of shapes
        if hasattr(obj, "Shapes") and isinstance(obj.Shapes, list) and len(obj.Shapes) > 0:
            print(f"Found compound shape via '{name}.Shapes'")
            # Try to create a compound shape
            try:
                compound = Part.makeCompound(obj.Shapes)
                return compound
            except Exception as e:
                print(f"Failed to create compound: {e}")
    
    # Check for potential arrays or lists of shapes in the environment
    for name, obj in local_env.items():
        if isinstance(obj, list) and len(obj) > 0:
            shapes = []
            for item in obj:
                if hasattr(item, "Shape") and isinstance(item.Shape, Part.Shape):
                    shapes.append(item.Shape)
                elif isinstance(item, Part.Shape):
                    shapes.append(item)
            
            if shapes:
                print(f"Found list of shapes via '{name}'")
                try:
                    compound = Part.makeCompound(shapes)
                    return compound
                except Exception as e:
                    print(f"Failed to create compound from list: {e}")
    
    # If document is available, check objects in the document
    if 'doc' in local_env and local_env['doc'] is not None:
        doc_obj = local_env['doc']
        if hasattr(doc_obj, 'Objects') and len(doc_obj.Objects) > 0:
            # First try to find the most recently created object
            for obj in reversed(doc_obj.Objects):
                if hasattr(obj, "Shape") and obj.Shape.isValid():
                    print(f"Found shape via most recent document object: {obj.Name}")
                    return obj.Shape
            
            # If that didn't work, try all objects
            shapes = []
            for obj in doc_obj.Objects:
                if hasattr(obj, "Shape") and obj.Shape.isValid():
                    shapes.append(obj.Shape)
            
            if shapes:
                if len(shapes) == 1:
                    print(f"Found single shape in document")
                    return shapes[0]
                else:
                    print(f"Found multiple shapes in document, creating compound")
                    try:
                        compound = Part.makeCompound(shapes)
                        return compound
                    except Exception as e:
                        print(f"Failed to create compound from document objects: {e}")
                        # Fall back to first valid shape
                        return shapes[0]
    
    print("No shape found in environment")
    return None

@app.post("/generate-cad/")
async def generate_cad(request: ShapeRequest):
    try:
        print(f"Received command to generate {request.output_format} file")
        if request.debug_mode:
            print(f"DEBUG MODE ENABLED")
            print(f"Processing command:\n{request.command}")
        
        # Reset document if possible
        if doc:
            try:
                doc.removeAllObjects()
                print("Document cleared")
            except Exception as e:
                print(f"Could not clear document: {e}")
        
        # Create a safe dictionary to execute the user command
        local_env = {
            "FreeCAD": FreeCAD,
            "Part": Part,
            "doc": doc
        }
        
        # Add App if available
        if 'App' in globals():
            local_env["App"] = App
        
        # Try to import additional modules that might be needed
        try:
            import Draft
            local_env["Draft"] = Draft
            print("Draft module imported")
        except ImportError:
            print("Draft module not available")
            
        try:
            import BOPTools
            local_env["BOPTools"] = BOPTools
            print("BOPTools module imported")
        except ImportError:
            print("BOPTools module not available")
            
        try:
            import PartDesign
            local_env["PartDesign"] = PartDesign
            print("PartDesign module imported")
        except ImportError:
            print("PartDesign module not available")
        
        # Enhanced module imports for complex shapes
        try:
            import Mesh
            local_env["Mesh"] = Mesh
            print("Mesh module imported")
        except ImportError:
            print("Mesh module not available")
        
        try:
            import Drawing
            local_env["Drawing"] = Drawing
            print("Drawing module imported")
        except ImportError:
            print("Drawing module not available")
            
        try:
            import BRepAlgoAPI
            local_env["BRepAlgoAPI"] = BRepAlgoAPI
            print("BRepAlgoAPI module imported")
        except ImportError:
            print("BRepAlgoAPI module not available")
            
        try:
            import Sketcher
            local_env["Sketcher"] = Sketcher
            print("Sketcher module imported")
        except ImportError:
            print("Sketcher module not available")
        
        # Execute the user's FreeCAD command dynamically
        print("Executing command...")
        try:
            exec(request.command, local_env)
            print("Command executed successfully")
        except Exception as exec_error:
            error_message = f"Command execution failed: {str(exec_error)}\n{traceback.format_exc()}"
            print(error_message)
            return JSONResponse(
                status_code=400,
                content={"error": error_message}
            )
        
        if request.debug_mode:
            print("Local environment variables after execution:")
            for key, value in local_env.items():
                if key not in ["FreeCAD", "Part", "App", "doc", "Draft", "BOPTools", "PartDesign", "Mesh", "Drawing", "BRepAlgoAPI", "Sketcher"]:
                    print(f"  {key}: {type(value)}")
        
        # Try to find the resulting shape
        shape = find_shape_in_env(local_env, request.debug_mode)
        
        # Check if shape was created and valid
        if shape is None:
            return JSONResponse(
                status_code=400,
                content={"error": "No valid FreeCAD shape was created. Ensure your command creates a valid Part.Shape object or object with a Shape attribute."}
            )
        
        if not shape.isValid():
            error_msg = "The generated shape is invalid."
            
            # Try to get more details about the invalid shape
            try:
                shape_errors = []
                for i, face in enumerate(shape.Faces):
                    try:
                        face.check(True)
                    except Exception as face_err:
                        shape_errors.append(f"Face {i}: {str(face_err)}")
                
                if shape_errors:
                    error_msg += " Issues detected: " + ", ".join(shape_errors[:3])
                    if len(shape_errors) > 3:
                        error_msg += f" and {len(shape_errors) - 3} more issues."
            except Exception as check_err:
                error_msg += f" Could not analyze shape errors: {str(check_err)}"
            
            return JSONResponse(
                status_code=400,
                content={"error": error_msg}
            )
        
        # Define output path for the generated CAD file
        output_dir = OUTPUT_DIR
        os.makedirs(output_dir, exist_ok=True)
        print(f"Output directory: {output_dir}")
        
        # Prepare filename and path
        extension = SUPPORTED_FORMATS[request.output_format]["extension"]
        output_path = os.path.join(output_dir, f"{request.filename}{extension}")
        
        # Remove existing file if it exists
        if os.path.exists(output_path):
            os.remove(output_path)
        
        # Export the shape based on the requested format
        print(f"Exporting to {request.output_format}...")
        try:
            if request.output_format == "stl":
                shape.exportStl(output_path)
            elif request.output_format == "step":
                shape.exportStep(output_path)
            elif request.output_format == "obj":
                shape.exportOBJ(output_path)
            elif request.output_format == "iges":
                shape.exportIges(output_path)
            elif request.output_format == "brep":
                shape.exportBrep(output_path)
            elif request.output_format == "fcstd" and doc:
                # For FreeCAD native format, save the document
                doc.saveAs(output_path)
            else:
                # Default to STL if format is unsupported
                shape.exportStl(output_path.replace(extension, ".stl"))
                output_path = output_path.replace(extension, ".stl")
        except Exception as export_err:
            error_msg = f"Failed to export shape: {str(export_err)}"
            print(error_msg)
            return JSONResponse(
                status_code=500,
                content={"error": error_msg}
            )
        
        # Check if file was successfully created
        if os.path.exists(output_path):
            print(f"File successfully saved to {output_path}")
            
            # Return the CAD file as a response
            return FileResponse(
                output_path,
                media_type=SUPPORTED_FORMATS[request.output_format]["media_type"],
                filename=os.path.basename(output_path)
            )
        else:
            return JSONResponse(
                status_code=500,
                content={"error": "File was not created successfully"}
            )
        
    except Exception as e:
        # Log the error traceback for debugging
        error_message = f"An error occurred: {str(e)}\n{traceback.format_exc()}"
        print(error_message)
        return JSONResponse(
            status_code=500,
            content={"error": error_message}
        )

# Add a health check endpoint
@app.get("/health")
async def health_check():
    try:
        version = getattr(FreeCAD, "Version", ["Unknown"])
        return {"status": "healthy", "freecad_version": version}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}

# Add a debugging endpoint to test FreeCAD functionality
@app.get("/test-shape/{shape_type}")
async def test_shape(shape_type: str):
    try:
        if shape_type == "box":
            shape = Part.makeBox(10, 10, 10)
        elif shape_type == "cylinder":
            shape = Part.makeCylinder(5, 10)
        elif shape_type == "sphere":
            shape = Part.makeSphere(5)
        elif shape_type == "cone":
            shape = Part.makeCone(5, 0, 10)
        elif shape_type == "torus":
            shape = Part.makeTorus(10, 2)
        elif shape_type == "compound":
            box = Part.makeBox(10, 10, 10, FreeCAD.Vector(0, 0, 0))
            cylinder = Part.makeCylinder(2, 15, FreeCAD.Vector(5, 5, 10))
            shape = Part.makeCompound([box, cylinder])
        else:
            return JSONResponse(
                status_code=400,
                content={"error": f"Unsupported shape type: {shape_type}"}
            )
        
        if shape.isValid():
            return {"status": "success", "message": f"{shape_type} created successfully", "volume": shape.Volume}
        else:
            return {"status": "error", "message": f"{shape_type} is invalid"}
            
    except Exception as e:
        return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)