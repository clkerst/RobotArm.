# RobotArm requirements and evidence plan

The requested payload is 200 g (0.200 kg). Its nominal weight under standard gravity is 1.96133 N. This force alone does not capture acceleration, self-weight, servo stall loads, or transient impacts. Those loads must be defined in the analysis before claiming adequate strength.

| ID | Requirement | Completion evidence |
| --- | --- | --- |
| RA01 | Provide the chosen joint architecture and confirm the number of independent axes. | Joint axis drawing, coordinate frames, actuator arrangement, and degree of freedom accounting. |
| RA02 | Meet the requested 20 × 20 × 20 cm motion space as interpreted and agreed. | Workspace definition, joint limits, kinematic model, sampling or proof of boundary coverage, and explicit payload condition. |
| RA03 | Manipulate a 200 g payload throughout the specified workspace. | Worst-case gravity and motion torque calculation for every joint, servo rating and operating voltage evidence, plus margins for tool and moving-link mass. |
| RA04 | Use robotic servos and include all equipment necessary to operate them. | Selected servo models, controller, power supply, wiring, protection, mounting, and compatibility documentation. Firmware is not a requested deliverable. |
| RA05 | Provide a complete, sourced bill of materials. | Vendor part numbers, quantity, price and currency, source URLs, purchased versus fabricated status, and total cost with date and exclusions. |
| RA06 | Provide every fabricated FDM component as a printable STL. | Complete part list, STL files with watertight printable solids, dimensions, print orientation, materials and settings, and quantities. |
| RA07 | Show assembly and electrical placement. | Mechanical assembly drawing, fastening and joint connection details, wire routing, controller/power locations, pinout, and wiring diagram with supply and signal grounds. |
| RA08 | Perform credible load FEA on the arm structure. | Mesh, boundary conditions, load cases including the 200 g payload, material values matched to print orientation, stress and displacement results, mesh convergence, and solver logs. |
| RA09 | Demonstrate system-level compatibility and feasible operation. | Current budget, servo signal compatibility, supply ratings, range of travel, cable clearance, and as-built validation steps. |
| RA10 | Keep design and test results reproducible. | Native/editable CAD or parametric source, source inputs, versions and hashes, calculations, test reports, and clear separation of model predictions from measured results. |

## Design decisions to complete first

1. The arm operates within a 20 × 20 × 20 cm cube with two independent joints. Select the two-joint architecture and define axis locations, joint limits, and which coordinates the end effector controls.
2. Define the reference point and origin for the cube. The 200 g payload is carried in usable positions. The end effector mass and its center of mass still need definition.
3. Define speed, acceleration, supply availability, environment and printer size, or document engineering assumptions that will be tested.
4. Select actual parts using vendor datasheets, then complete torque analysis, CAD, STL generation, electrical drawings, and a fresh FEA run.

Mechanical, electronic, CAD, procurement, and FEA evidence must agree on one revision. Physical performance remains pending until actual assembly and test records exist.
