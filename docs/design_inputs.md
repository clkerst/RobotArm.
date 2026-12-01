# RobotArm design inputs

These decisions determine the calculations, CAD, controls, procurement, and acceptance tests. Values in this document are open until supplied or approved for this project.

| Decision | Current status | Design and verification consequence |
| --- | --- | --- |
| Joint arrangement | Open. Two independently actuated degrees of freedom required. | Defines kinematic equations, joint axes, and workspace. |
| Workspace and required reach | Open. | Sets link lengths and candidate mounting positions. |
| Payload and end effector | Open. | Sets torque and bending loads. Include the gripper/tool mass. |
| Motion speed and acceleration | Open. | Sets motor torque, gearing, dynamic loads, and stopping tests. |
| Joint travel limits | Open. | Sets mechanical stops, collision envelope, and wiring routing. |
| Positional accuracy and repeatability | Open. | Sets feedback, transmission, and calibration checks. |
| Base attachment and environment | Open. | Sets stability, anchoring, ingress, and temperature assumptions. |
| Power and control interface | Open. | Determines electrical architecture and software interfaces. |
| Fabrication and budget | Open. | Determines material and supplier selection. |
| Safety and failure response | Open. | Determines guards, emergency stop, limit switches, and test procedures. |

Once joint arrangement is selected, establish a coordinate frame and document both joints' positive directions. Then define a reachable workspace and payload before assigning link lengths or selecting actuators. Add each agreed requirement to `config/verification.json` and map it to an actual automated check or physical record. Archive measurements and vendor sources alongside the design when used.
