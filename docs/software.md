# Software choices from the source branch

The source branch ran Python 3.12 with pinned Python packages and a GitHub Actions workflow. The generic harness here runs with the Python standard library. Add tools according to the work a project actually performs.

| Use | Source branch software | Add to a project when needed |
| --- | --- | --- |
| Native parameterized CAD | FreeCAD 1.0, installed separately on the CI host | Building or validating native FreeCAD documents |
| Independent STEP geometry tests | CadQuery 2.7.0, cadquery-ocp 7.8.1.1.post1 | Checking the produced STEP files using a separate geometry reader |
| Mesh generation | gmsh 4.15.2 | Producing and validating a numerical mesh |
| Finite element analysis | CalculiX via cad-ccx 2.23.0 | Executing FEM and checking actual solver outputs |
| Numerical calculation and figures | numpy 2.3.5, matplotlib 3.10.8 | Numerical algorithms or static plots |
| Interactive visualization | plotly 7.1.0, narwhals 2.29.0 | Building interactive results |
| Report generation | python-docx 1.2.0, Pillow 13.0.0 | Generating editable reports and images |
| Workflow YAML validation | PyYAML 6.0.3 | Validating YAML inside custom project stages |

The source workflow installed `libglu1-mesa`, `libgl1`, and FreeCAD on Ubuntu 24.04. Its Python packages were tested in `requirements.lock`. These are recorded as a migration reference, not installed as dependencies for an unconfigured project. Add native packages and pins to the project's workflow and lockfile as each configured stage needs them.

Keep CAD/mesh/solver checks independent of the data they are verifying. Import generated STEP files for dimensional and collision checks. Log the exact command, version, status, source hashes, and output hashes for a numerical solve. Distinguish a successful process exit from an accepted physical or engineering result.
