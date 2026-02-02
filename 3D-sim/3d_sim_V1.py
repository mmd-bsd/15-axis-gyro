import sys
import numpy as np
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QSlider, QLineEdit, QPushButton, QComboBox) # --- NEW ---
from PyQt5.QtCore import Qt, pyqtSignal
import serial
import serial.tools.list_ports # --- NEW ---
import threading
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from math import cos, sin, radians

class BoxOrientationViewer(QMainWindow):
    angles_received = pyqtSignal(int, int, int)

    def __init__(self):
        super().__init__()

        # Initialize angles
        self.roll = 0
        self.pitch = 0
        self.yaw = 0
        self.angles_received.connect(self.update_angles_from_serial)

        # Serial port handling
        self.serial_thread = None
        self.serial_running = False
        self.serial_port = None
        self.baudrate = 115200

        self.box_poly = None
        self.initial_vertices = np.array([
            [-1, -0.5, -0.2],  # 0
            [1, -0.5, -0.2],   # 1
            [1, 0.5, -0.2],    # 2
            [-1, 0.5, -0.2],   # 3
            [-1, -0.5, 0.2],   # 4
            [1, -0.5, 0.2],    # 5
            [1, 0.5, 0.2],     # 6
            [-1, 0.5, 0.2]     # 7
        ])

        # Set up the UI
        self.init_ui()
        
        # --- NEW: Populate COM ports on startup ---
        self.populate_ports()
        
        self.update_box()

    def init_ui(self):
        self.setWindowTitle("3D Box Orientation Viewer (PyQt5)")
        self.setGeometry(100, 100, 800, 600)

        # Control panel
        control_panel = QWidget()
        control_layout = QVBoxLayout(control_panel)
        control_layout.setAlignment(Qt.AlignTop)

        # --- NEW: COM Port Selection UI ---
        port_layout = QHBoxLayout()
        self.port_combo = QComboBox()
        port_layout.addWidget(QLabel("COM Port:"))
        port_layout.addWidget(self.port_combo)
        
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.populate_ports)
        port_layout.addWidget(self.refresh_button)
        control_layout.addLayout(port_layout)
        # --- END NEW ---
        
        # Serial input controls
        self.serial_button = QPushButton("Start Serial")
        self.serial_button.setCheckable(True)
        self.serial_button.clicked.connect(self.toggle_serial)
        control_layout.addWidget(self.serial_button)

        # Main widget and layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # (Rest of the slider/entry UI is unchanged)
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
        control_layout.addStretch()
        
        self.figure = Figure(figsize=(6, 6))
        self.canvas = FigureCanvas(self.figure)
        self.ax = self.figure.add_subplot(111, projection='3d')
        
        self.setup_plot()

        main_layout.addWidget(control_panel, stretch=1)
        main_layout.addWidget(self.canvas, stretch=3)

    # --- NEW: Function to find and list available COM ports ---
    def populate_ports(self):
        """Finds available COM ports and adds them to the combo box."""
        self.port_combo.clear()
        ports = serial.tools.list_ports.comports()
        for port in sorted(ports):
            self.port_combo.addItem(port.device)
        if not ports:
            self.port_combo.addItem("No ports found")

    def setup_plot(self):
        self.ax.set_xlim([-1.5, 1.5])
        self.ax.set_ylim([-1.5, 1.5])
        self.ax.set_zlim([-1.5, 1.5])
        self.ax.set_xlabel('X (Roll)')
        self.ax.set_ylabel('Y (Pitch)')
        self.ax.set_zlabel('Z (Yaw)')
        self.ax.set_title('Box Orientation')
        self.ax.quiver(0, 0, 0, 1.5, 0, 0, color='r', arrow_length_ratio=0.1, label='X')
        self.ax.quiver(0, 0, 0, 0, 1.5, 0, color='g', arrow_length_ratio=0.1, label='Y')
        self.ax.quiver(0, 0, 0, 0, 0, 1.5, color='b', arrow_length_ratio=0.1, label='Z')
        self.ax.legend()
        faces_by_indices = [
            [self.initial_vertices[0], self.initial_vertices[1], self.initial_vertices[2], self.initial_vertices[3]],
            [self.initial_vertices[4], self.initial_vertices[5], self.initial_vertices[6], self.initial_vertices[7]],
            [self.initial_vertices[0], self.initial_vertices[1], self.initial_vertices[5], self.initial_vertices[4]],
            [self.initial_vertices[2], self.initial_vertices[3], self.initial_vertices[7], self.initial_vertices[6]],
            [self.initial_vertices[1], self.initial_vertices[2], self.initial_vertices[6], self.initial_vertices[5]],
            [self.initial_vertices[0], self.initial_vertices[3], self.initial_vertices[7], self.initial_vertices[4]]
        ]
        self.box_poly = Poly3DCollection(faces_by_indices, alpha=0.8, linewidths=1, edgecolor='k')
        colors = ['red', 'green', 'blue', 'yellow', 'purple', 'cyan']
        self.box_poly.set_facecolor(colors)
        self.ax.add_collection3d(self.box_poly)

    def update_angle(self, angle_type, value):
        setattr(self, angle_type, value)
        entry = getattr(self, f"{angle_type}_entry")
        entry.setText(f"{value}")
        self.update_box()

    def update_from_entry(self, angle_type):
        entry = getattr(self, f"{angle_type}_entry")
        slider = getattr(self, f"{angle_type}_slider")
        try:
            value = int(entry.text())
            value = max(-180, min(180, value))
            setattr(self, angle_type, value)
            slider.setValue(value)
            self.update_box()
        except ValueError:
            entry.setText(f"{getattr(self, angle_type)}")

    def reset_angles(self):
        self.roll_slider.setValue(0)
        self.pitch_slider.setValue(0)
        self.yaw_slider.setValue(0)

    def rotation_matrix(self):
        roll, pitch, yaw = map(radians, [self.roll, self.pitch, self.yaw])
        Rx = np.array([[1, 0, 0], [0, cos(roll), -sin(roll)], [0, sin(roll), cos(roll)]])
        Ry = np.array([[cos(pitch), 0, sin(pitch)], [0, 1, 0], [-sin(pitch), 0, cos(pitch)]])
        Rz = np.array([[cos(yaw), -sin(yaw), 0], [sin(yaw), cos(yaw), 0], [0, 0, 1]])
        return Rz @ Ry @ Rx

    def toggle_serial(self):
        if self.serial_button.isChecked():
            # --- MODIFIED: Disable port selection while running ---
            self.port_combo.setEnabled(False)
            self.refresh_button.setEnabled(False)
            self.serial_button.setText("Stop Serial")
            self.serial_running = True
            self.serial_thread = threading.Thread(target=self.read_serial, daemon=True)
            self.serial_thread.start()
        else:
            self.serial_running = False
            self.serial_button.setText("Start Serial")
            if self.serial_port and self.serial_port.is_open:
                self.serial_port.close()
            # --- MODIFIED: Re-enable port selection ---
            self.port_combo.setEnabled(True)
            self.refresh_button.setEnabled(True)

    def read_serial(self):
        # --- MODIFIED: Get port from the combo box ---
        port_name = self.port_combo.currentText()
        if not port_name or "No ports" in port_name:
            print("Error: No COM port selected.")
            self.serial_running = False
            self.serial_button.setChecked(False)
            self.serial_button.setText("Start Serial")
            self.port_combo.setEnabled(True)
            self.refresh_button.setEnabled(True)
            return

        try:
            self.serial_port = serial.Serial(port_name, self.baudrate, timeout=1)
        except serial.SerialException as e:
            print(f"Error opening serial port {port_name}: {e}")
            self.serial_running = False
            self.serial_button.setChecked(False)
            self.serial_button.setText("Start Serial")
            self.port_combo.setEnabled(True)
            self.refresh_button.setEnabled(True)
            return

        while self.serial_running:
            try:
                if self.serial_port.in_waiting > 0:
                    line = self.serial_port.readline().decode('utf-8', errors='ignore').strip()
                    if line:
                        parts = [float(x) for x in line.split(',')]
                        if len(parts) == 3:
                            roll, pitch, yaw = int(parts[0]), int(parts[1]), int(parts[2])
                            self.angles_received.emit(roll, pitch, yaw)
            except Exception as e:
                print(f"Error reading serial line: {e}")
                pass

    def update_angles_from_serial(self, roll, pitch, yaw):
        self.roll_slider.blockSignals(True)
        self.pitch_slider.blockSignals(True)
        self.yaw_slider.blockSignals(True)

        self.roll_slider.setValue(roll)
        self.pitch_slider.setValue(pitch)
        self.yaw_slider.setValue(yaw)
        
        self.roll_slider.blockSignals(False)
        self.pitch_slider.blockSignals(False)
        self.yaw_slider.blockSignals(False)

        self.roll_entry.setText(str(roll))
        self.pitch_entry.setText(str(pitch))
        self.yaw_entry.setText(str(yaw))
        
        self.roll = roll
        self.pitch = pitch
        self.yaw = yaw
        
        self.update_box()

    def update_box(self):
        if self.box_poly is None:
            return
        rotation = self.rotation_matrix()
        rotated_vertices = np.dot(self.initial_vertices, rotation.T)
        faces = [
            [rotated_vertices[0], rotated_vertices[1], rotated_vertices[2], rotated_vertices[3]],
            [rotated_vertices[4], rotated_vertices[5], rotated_vertices[6], rotated_vertices[7]],
            [rotated_vertices[0], rotated_vertices[1], rotated_vertices[5], rotated_vertices[4]],
            [rotated_vertices[2], rotated_vertices[3], rotated_vertices[7], rotated_vertices[6]],
            [rotated_vertices[1], rotated_vertices[2], rotated_vertices[6], rotated_vertices[5]],
            [rotated_vertices[0], rotated_vertices[3], rotated_vertices[7], rotated_vertices[4]]
        ]
        self.box_poly.set_verts(faces)
        self.canvas.draw_idle()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    viewer = BoxOrientationViewer()
    viewer.show()
    sys.exit(app.exec_())