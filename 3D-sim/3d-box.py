import sys
import numpy as np
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSlider, QDoubleSpinBox
from PyQt5.QtCore import Qt 
from PyQt5.QtGui import QVector3D
import pyqtgraph.opengl as gl
from scipy.spatial.transform import Rotation as R

class BoxOrientationApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("3D Box Orientation")
        self.setGeometry(100, 100, 800, 600)

        self.init_ui()
        self.update_box_orientation()

    def init_ui(self):
        main_layout = QHBoxLayout()

        # Control Panel (Left Side)
        control_panel_layout = QVBoxLayout()
        control_panel_layout.setAlignment(Qt.AlignTop)

        # Roll Slider
        self.roll_label = QLabel("Roll (X-axis): 0°")
        self.roll_slider = QSlider(Qt.Horizontal)
        self.roll_slider.setRange(-180, 180)
        self.roll_slider.setValue(0)
        self.roll_slider.setTickPosition(QSlider.TicksBothSides)
        self.roll_slider.setTickInterval(45)
        self.roll_slider.valueChanged.connect(self.update_roll)
        self.roll_slider.valueChanged.connect(lambda value: self.roll_spinbox.setValue(value))

        self.roll_spinbox = QDoubleSpinBox()
        self.roll_spinbox.setRange(-180, 180)
        self.roll_spinbox.setValue(0)
        self.roll_spinbox.setSingleStep(1)
        self.roll_spinbox.valueChanged.connect(self.update_roll_from_spinbox)

        roll_layout = QHBoxLayout()
        roll_layout.addWidget(self.roll_label)
        roll_layout.addWidget(self.roll_slider)
        roll_layout.addWidget(self.roll_spinbox)
        control_panel_layout.addLayout(roll_layout)


        # Pitch Slider
        self.pitch_label = QLabel("Pitch (Y-axis): 0°")
        self.pitch_slider = QSlider(Qt.Horizontal)
        self.pitch_slider.setRange(-180, 180)
        self.pitch_slider.setValue(0)
        self.pitch_slider.setTickPosition(QSlider.TicksBothSides)
        self.pitch_slider.setTickInterval(45)
        self.pitch_slider.valueChanged.connect(self.update_pitch)
        self.pitch_slider.valueChanged.connect(lambda value: self.pitch_spinbox.setValue(value))

        self.pitch_spinbox = QDoubleSpinBox()
        self.pitch_spinbox.setRange(-180, 180)
        self.pitch_spinbox.setValue(0)
        self.pitch_spinbox.setSingleStep(1)
        self.pitch_spinbox.valueChanged.connect(self.update_pitch_from_spinbox)

        pitch_layout = QHBoxLayout()
        pitch_layout.addWidget(self.pitch_label)
        pitch_layout.addWidget(self.pitch_slider)
        pitch_layout.addWidget(self.pitch_spinbox)
        control_panel_layout.addLayout(pitch_layout)


        # Yaw Slider
        self.yaw_label = QLabel("Yaw (Z-axis): 0°")
        self.yaw_slider = QSlider(Qt.Horizontal)
        self.yaw_slider.setRange(-180, 180)
        self.yaw_slider.setValue(0)
        self.yaw_slider.setTickPosition(QSlider.TicksBothSides)
        self.yaw_slider.setTickInterval(45)
        self.yaw_slider.valueChanged.connect(self.update_yaw)
        self.yaw_slider.valueChanged.connect(lambda value: self.yaw_spinbox.setValue(value))

        self.yaw_spinbox = QDoubleSpinBox()
        self.yaw_spinbox.setRange(-180, 180)
        self.yaw_spinbox.setValue(0)
        self.yaw_spinbox.setSingleStep(1)
        self.yaw_spinbox.valueChanged.connect(self.update_yaw_from_spinbox)

        yaw_layout = QHBoxLayout()
        yaw_layout.addWidget(self.yaw_label)
        yaw_layout.addWidget(self.yaw_slider)
        yaw_layout.addWidget(self.yaw_spinbox)
        control_panel_layout.addLayout(yaw_layout)

        main_layout.addLayout(control_panel_layout)

        # 3D View (Right Side)
        self.view_widget = gl.GLViewWidget()
        self.view_widget.opts['distance'] = 10  # Camera distance
        self.view_widget.opts['center'] = QVector3D(0, 0, 0)

        # Add a grid for reference
        grid = gl.GLGridItem()
        grid.translate(0, 0, -0.5)
        self.view_widget.addItem(grid)

        # Define cube vertices and faces (a simple unit cube)
        self.verts = np.array([
            [0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0],  # Bottom face
            [0, 0,.5], [1, 0, .5], [1, 1, .5], [0, 1, .5]   # Top face
        ]) - 0.5 # Center the cube at (0,0,0)

        self.faces = np.array([
            [0, 1, 2], [0, 2, 3],  # Bottom
            [4, 5, 6], [4, 6, 7],  # Top
            [0, 1, 5], [0, 5, 4],  # Front
            [2, 3, 7], [2, 7, 6],  # Back
            [1, 2, 6], [1, 6, 5],  # Right
            [0, 3, 7], [0, 7, 4]   # Left
        ])

        # Define colors for each face (optional, for better visualization)
        colors = np.array([
            [0.5, 0.5, 0.5, 1], [0.5, 0.5, 0.5, 1], # Bottom
            [1, 0, 0, 1], [1, 0, 0, 1], # Top (Red)
            [0, 1, 0, 1], [0, 1, 0, 1], # Front (Green)
            [0, 0, 1, 1], [0, 0, 1, 1], # Back (Blue)
            [1, 1, 0, 1], [1, 1, 0, 1], # Right (Yellow)
            [0, 1, 1, 1], [0, 1, 1, 1]  # Left (Cyan)
        ])
        # Duplicate colors for each triangle (2 triangles per face, 6 faces = 12 sets of colors)
        face_colors = np.repeat(colors, 1, axis=0) # No, colors are per face, and there are 2 triangles per face, so 12 triangles total.
        # Let's assign a single color per face for simplicity for now, or use a mesh item that handles shading
        # For GLMeshItem, colors are per vertex or per face. Let's make it simpler:
        face_colors = np.array([
            [0.5, 0.5, 0.5, 1], # Bottom 1
            [0.5, 0.5, 0.5, 1], # Bottom 2
            [1, 0, 0, 1], # Top 1
            [1, 0, 0, 1], # Top 2
            [0, 1, 0, 1], # Front 1
            [0, 1, 0, 1], # Front 2
            [0, 0, 1, 1], # Back 1
            [0, 0, 1, 1], # Back 2
            [1, 1, 0, 1], # Right 1
            [1, 1, 0, 1], # Right 2
            [0, 1, 1, 1], # Left 1
            [0, 1, 1, 1]  # Left 2
        ])


        self.box_mesh = gl.GLMeshItem(vertexes=self.verts, faces=self.faces, faceColors=face_colors, drawEdges=True, edgeColor=(0,0,0,0.5))
        self.view_widget.addItem(self.box_mesh)
        
        main_layout.addWidget(self.view_widget, 1) # Set stretch factor for the 3D view

        self.setLayout(main_layout)

        self.current_roll = 0
        self.current_pitch = 0
        self.current_yaw = 0

    def update_roll(self, value):
        self.current_roll = value
        self.roll_label.setText(f"Roll (X-axis): {value}°")
        self.update_box_orientation()

    def update_roll_from_spinbox(self, value):
        self.current_roll = int(value) # Spinbox gives float, convert to int for slider
        self.roll_slider.setValue(int(value))
        self.roll_label.setText(f"Roll (X-axis): {int(value)}°")
        self.update_box_orientation()

    def update_pitch(self, value):
        self.current_pitch = value
        self.pitch_label.setText(f"Pitch (Y-axis): {value}°")
        self.update_box_orientation()

    def update_pitch_from_spinbox(self, value):
        self.current_pitch = int(value)
        self.pitch_slider.setValue(int(value))
        self.pitch_label.setText(f"Pitch (Y-axis): {int(value)}°")
        self.update_box_orientation()

    def update_yaw(self, value):
        self.current_yaw = value
        self.yaw_label.setText(f"Yaw (Z-axis): {value}°")
        self.update_box_orientation()

    def update_yaw_from_spinbox(self, value):
        self.current_yaw = int(value)
        self.yaw_slider.setValue(int(value))
        self.yaw_label.setText(f"Yaw (Z-axis): {int(value)}°")
        self.update_box_orientation()


    def update_box_orientation(self):
        # Create a rotation object from Euler angles (roll, pitch, yaw)
        # SciPy's Rotation class expects angles in radians
        # Order of application can be important, here assuming 'xyz' (intrinsic rotations)
        # Commonly, roll is X, pitch is Y, yaw is Z.
        # Ensure you understand the convention your input angles represent (e.g., aerospace standard)
        # Here we'll use 'xyz' Euler angles for roll (X), pitch (Y), yaw (Z)
        r = R.from_euler('xyz', [self.current_roll, self.current_pitch, self.current_yaw], degrees=True)

        # Get the rotation matrix
        rotation_matrix = r.as_matrix()

        # Create a 4x4 transformation matrix
        transform_matrix = np.eye(4)
        transform_matrix[:3, :3] = rotation_matrix

        # Apply the transformation matrix to the box
        self.box_mesh.setTransform(transform_matrix)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = BoxOrientationApp()
    window.show()
    sys.exit(app.exec_())