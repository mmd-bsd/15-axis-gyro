import sys
import numpy as np
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QLabel, QSlider, QLineEdit, QPushButton)
from PyQt5.QtCore import Qt, QTimer
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from math import cos, sin, radians

from PyQt5.QtCore import Qt, pyqtSignal
import serial
import serial.tools.list_ports
import threading

class BoxOrientationViewer(QMainWindow):
    angles_received = pyqtSignal(int, int, int)  # Add this line
    def __init__(self):
        super().__init__()
        
        # Initialize angles
        self.roll = 0
        self.pitch = 0
        self.yaw = 0
        self.angles_received.connect(self.update_angles_from_serial)  # Connect the signal
        self.serial_thread = None
        self.serial_running = False
        self.serial_port = None  # Set this to your port, e.g. 'COM3'
        self.baudrate = 115200     # Set your baudrate
        
        # Set up the UI
        self.init_ui()
        
        # Draw initial box
        self.update_box()
    
    def init_ui(self):
        self.setWindowTitle("3D Box Orientation Viewer (PyQt5)")
        self.setGeometry(100, 100, 800, 600)
        

         # Control panel
        control_panel = QWidget()
        control_layout = QVBoxLayout(control_panel)
        control_layout.setAlignment(Qt.AlignTop)
        # Serial input controls
        self.serial_button = QPushButton("Start Serial")
        self.serial_button.setCheckable(True)
        self.serial_button.clicked.connect(self.toggle_serial)
        control_layout.addWidget(self.serial_button)
        # Main widget and layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        
       
        
        # Roll control
        roll_label = QLabel("Roll (X-axis):")
        self.roll_slider = QSlider(Qt.Horizontal)
        self.roll_slider.setRange(-180, 180)
        self.roll_slider.setValue(0)
        self.roll_slider.valueChanged.connect(lambda v: self.update_angle('roll', v))
        self.roll_entry = QLineEdit("0")
        self.roll_entry.setMaximumWidth(60)
        self.roll_entry.returnPressed.connect(lambda: self.update_from_entry('roll'))
        
        roll_layout = QHBoxLayout()
        roll_layout.addWidget(roll_label)
        roll_layout.addWidget(self.roll_slider)
        roll_layout.addWidget(self.roll_entry)
        control_layout.addLayout(roll_layout)
        
        # Pitch control
        pitch_label = QLabel("Pitch (Y-axis):")
        self.pitch_slider = QSlider(Qt.Horizontal)
        self.pitch_slider.setRange(-180, 180)
        self.pitch_slider.setValue(0)
        self.pitch_slider.valueChanged.connect(lambda v: self.update_angle('pitch', v))
        self.pitch_entry = QLineEdit("0")
        self.pitch_entry.setMaximumWidth(60)
        self.pitch_entry.returnPressed.connect(lambda: self.update_from_entry('pitch'))
        
        pitch_layout = QHBoxLayout()
        pitch_layout.addWidget(pitch_label)
        pitch_layout.addWidget(self.pitch_slider)
        pitch_layout.addWidget(self.pitch_entry)
        control_layout.addLayout(pitch_layout)
        
        # Yaw control
        yaw_label = QLabel("Yaw (Z-axis):")
        self.yaw_slider = QSlider(Qt.Horizontal)
        self.yaw_slider.setRange(-180, 180)
        self.yaw_slider.setValue(0)
        self.yaw_slider.valueChanged.connect(lambda v: self.update_angle('yaw', v))
        self.yaw_entry = QLineEdit("0")
        self.yaw_entry.setMaximumWidth(60)
        self.yaw_entry.returnPressed.connect(lambda: self.update_from_entry('yaw'))
        
        yaw_layout = QHBoxLayout()
        yaw_layout.addWidget(yaw_label)
        yaw_layout.addWidget(self.yaw_slider)
        yaw_layout.addWidget(self.yaw_entry)
        control_layout.addLayout(yaw_layout)
        
        # Reset button
        reset_button = QPushButton("Reset")
        reset_button.clicked.connect(self.reset_angles)
        control_layout.addWidget(reset_button)
        
        # Add some stretch to push controls to top
        control_layout.addStretch()
        
        # Matplotlib Figure
        self.figure = Figure(figsize=(6, 6))
        self.canvas = FigureCanvas(self.figure)
        self.ax = self.figure.add_subplot(111, projection='3d')
        
        # Set up the 3D axes
        self.ax.set_xlim([-1.5, 1.5])
        self.ax.set_ylim([-1.5, 1.5])
        self.ax.set_zlim([-1.5, 1.5])
        self.ax.set_xlabel('X')
        self.ax.set_ylabel('Y')
        self.ax.set_zlabel('Z')
        self.ax.set_title('Box Orientation')
        
        # Add to main layout
        main_layout.addWidget(control_panel, stretch=1)
        main_layout.addWidget(self.canvas, stretch=3)
    
    def update_angle(self, angle_type, value):
        # Update the angle value
        setattr(self, angle_type, value)
        
        # Update the corresponding entry
        entry = getattr(self, f"{angle_type}_entry")
        entry.setText(f"{value}")
        
        # Update the box visualization
        self.update_box()
    
    def update_from_entry(self, angle_type):
        entry = getattr(self, f"{angle_type}_entry")
        slider = getattr(self, f"{angle_type}_slider")
        
        try:
            value = int(entry.text())
            # Keep angle within -180 to 180 range
            value = (value + 180) % 360 - 180
            setattr(self, angle_type, value)
            slider.setValue(value)
            self.update_box()
        except ValueError:
            # If invalid input, revert to current value
            entry.setText(f"{getattr(self, angle_type)}")
    
    def reset_angles(self):
        self.roll = 0
        self.pitch = 0
        self.yaw = 0
        
        self.roll_slider.setValue(0)
        self.pitch_slider.setValue(0)
        self.yaw_slider.setValue(0)
        
        self.roll_entry.setText("0")
        self.pitch_entry.setText("0")
        self.yaw_entry.setText("0")
        
        self.update_box()
    
    def rotation_matrix(self):
        # Convert angles to radians
        roll = radians(self.roll)
        pitch = radians(self.pitch)
        yaw = radians(self.yaw)
        
        # Rotation matrices for each axis
        Rx = np.array([
            [1, 0, 0],
            [0, cos(roll), -sin(roll)],
            [0, sin(roll), cos(roll)]
        ])
        
        Ry = np.array([
            [cos(pitch), 0, sin(pitch)],
            [0, 1, 0],
            [-sin(pitch), 0, cos(pitch)]
        ])
        
        Rz = np.array([
            [cos(yaw), -sin(yaw), 0],
            [sin(yaw), cos(yaw), 0],
            [0, 0, 1]
        ])
        
        # Combined rotation matrix (order: yaw -> pitch -> roll)
        return Rz @ Ry @ Rx
    
    def toggle_serial(self):
        if self.serial_button.isChecked():
            self.serial_button.setText("Stop Serial")
            self.serial_running = True
            self.serial_thread = threading.Thread(target=self.read_serial, daemon=True)
            self.serial_thread.start()
        else:
            self.serial_button.setText("Start Serial")
            self.serial_running = False
            if self.serial_port:
                self.serial_port.close()

    def read_serial(self):
        try:
            self.serial_port = serial.Serial('COM8', self.baudrate, timeout=1)
            while self.serial_running:
                line = self.serial_port.readline().decode('utf-8').strip()
                if line:
                    try:
                        parts = [float(x) for x in line.split(',')]
                        if len(parts) == 3:
                            roll = int((parts[0] + 180) % 360 - 180)
                            pitch = int((parts[1] + 180) % 360 - 180)
                            yaw = int((parts[2] + 180) % 360 - 180)
                            self.angles_received.emit(roll, pitch, yaw)  # Emit the signal
                    except Exception:
                        pass
        except Exception as e:
            print(f"Serial error: {e}")

    def update_angles_from_serial(self, roll, pitch, yaw):
        self.roll = roll
        self.pitch = pitch
        self.yaw = yaw
        self.roll_slider.setValue(roll)
        self.pitch_slider.setValue(pitch)
        self.yaw_slider.setValue(yaw)
        self.roll_entry.setText(str(roll))
        self.pitch_entry.setText(str(pitch))
        self.yaw_entry.setText(str(yaw))
        self.update_box()
    def update_box(self):
        # Clear previous box
        self.ax.clear()
        
        # Set up the 3D axes again
        self.ax.set_xlim([-1.5, 1.5])
        self.ax.set_ylim([-1.5, 1.5])
        self.ax.set_zlim([-1.5, 1.5])
        self.ax.set_xlabel('X')
        self.ax.set_ylabel('Y')
        self.ax.set_zlabel('Z')
        self.ax.set_title('Box Orientation')
        
        # Draw axes
        self.ax.quiver(0, 0, 0, 2, 0, 0, color='r', arrow_length_ratio=0.1, label='X')
        self.ax.quiver(0, 0, 0, 0, 2, 0, color='g', arrow_length_ratio=0.1, label='Y')
        self.ax.quiver(0, 0, 0, 0, 0, 2, color='b', arrow_length_ratio=0.1, label='Z')
        self.ax.legend()
        
        # Define the vertices of the box (centered at origin)
        vertices = np.array([
            [-1, -0.5, -0.2],  # 0
            [1, -0.5, -0.2],   # 1
            [1, 0.5, -0.2],    # 2
            [-1, 0.5, -0.2],   # 3
            [-1, -0.5, 0.2],   # 4
            [1, -0.5, 0.2],    # 5
            [1, 0.5, 0.2],     # 6
            [-1, 0.5, 0.2]      # 7
        ])
        
        # Apply rotation
        rotation = self.rotation_matrix()
        rotated_vertices = np.dot(vertices, rotation.T)
        
        # Define the 6 faces of the box
        faces = [
            [rotated_vertices[0], rotated_vertices[1], rotated_vertices[2], rotated_vertices[3]],  # bottom
            [rotated_vertices[4], rotated_vertices[5], rotated_vertices[6], rotated_vertices[7]],  # top
            [rotated_vertices[0], rotated_vertices[1], rotated_vertices[5], rotated_vertices[4]],  # front
            [rotated_vertices[2], rotated_vertices[3], rotated_vertices[7], rotated_vertices[6]],  # back
            [rotated_vertices[1], rotated_vertices[2], rotated_vertices[6], rotated_vertices[5]],  # right
            [rotated_vertices[0], rotated_vertices[3], rotated_vertices[7], rotated_vertices[4]]   # left
        ]
        
        # Create a 3D polygon collection
        poly = Poly3DCollection(faces, alpha=0.8, linewidths=1, edgecolor='k')
        
        # Different colors for each face
        colors = ['red', 'green', 'blue', 'yellow', 'purple', 'cyan']
        poly.set_facecolor(colors)
        
        # Add the box to the plot
        self.ax.add_collection3d(poly)
        
        # Redraw the canvas
        self.canvas.draw()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    viewer = BoxOrientationViewer()
    viewer.show()
    sys.exit(app.exec_())