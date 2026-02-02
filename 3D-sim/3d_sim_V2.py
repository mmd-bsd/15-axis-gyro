import sys
import numpy as np
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QSlider, QLineEdit, QPushButton, QComboBox, QStatusBar
)
from PyQt5.QtCore import Qt, pyqtSignal, QThread, QObject
import serial
import serial.tools.list_ports
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from math import cos, sin, radians


# ---------------- SERIAL HANDLER ----------------
class SerialReader(QThread):
    angles_received = pyqtSignal(int, int, int)
    error = pyqtSignal(str)

    def __init__(self, port, baudrate=115200):
        super().__init__()
        self.port_name = port
        self.baudrate = baudrate
        self.running = False

    def run(self):
        try:
            with serial.Serial(self.port_name, self.baudrate, timeout=1) as ser:
                self.running = True
                while self.running:
                    try:
                        line = ser.readline().decode('utf-8', errors='ignore').strip()
                        if not line:
                            continue
                        parts = line.split(',')
                        if len(parts) != 3:
                            continue
                        roll, pitch, yaw = map(lambda x: int(float(x)), parts)
                        self.angles_received.emit(roll, pitch, yaw)
                    except Exception:
                        continue
        except serial.SerialException as e:
            self.error.emit(str(e))

    def stop(self):
        self.running = False
        self.wait()


# ---------------- MAIN VIEWER ----------------
class BoxOrientationViewer(QMainWindow):
    def __init__(self):
        super().__init__()

        self.roll = 0
        self.pitch = 0
        self.yaw = 0

        self.serial_thread = None

        self.initial_vertices = np.array([
            [-1, -0.5, -0.2],
            [ 1, -0.5, -0.2],
            [ 1,  0.5, -0.2],
            [-1,  0.5, -0.2],
            [-1, -0.5,  0.2],
            [ 1, -0.5,  0.2],
            [ 1,  0.5,  0.2],
            [-1,  0.5,  0.2]
        ])

        self.init_ui()
        self.populate_ports()
        self.update_box()

    def init_ui(self):
        self.setWindowTitle("3D Box Orientation Viewer")
        self.setGeometry(100, 100, 900, 600)

        # --- STATUS BAR ---
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)

        # --- CONTROL PANEL ---
        control_panel = QWidget()
        control_layout = QVBoxLayout(control_panel)
        control_layout.setAlignment(Qt.AlignTop)

        # COM Port selection
        port_layout = QHBoxLayout()
        self.port_combo = QComboBox()
        port_layout.addWidget(QLabel("COM Port:"))
        port_layout.addWidget(self.port_combo)

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.populate_ports)
        port_layout.addWidget(self.refresh_button)
        control_layout.addLayout(port_layout)

        # Serial start/stop button
        self.serial_button = QPushButton("Start Serial")
        self.serial_button.setCheckable(True)
        self.serial_button.clicked.connect(self.toggle_serial)
        control_layout.addWidget(self.serial_button)

        # Roll/Pitch/Yaw sliders
        self.controls = {}
        for axis in ["roll", "pitch", "yaw"]:
            control_layout.addLayout(self.create_angle_control(axis))

        # Reset button
        reset_button = QPushButton("Reset")
        reset_button.clicked.connect(self.reset_angles)
        control_layout.addWidget(reset_button)
        control_layout.addStretch()

        # --- PLOT ---
        self.figure = Figure()
        self.canvas = FigureCanvas(self.figure)
        self.ax = self.figure.add_subplot(111, projection='3d')
        self.setup_plot()

        # --- MAIN LAYOUT ---
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)
        main_layout.addWidget(control_panel, stretch=1)
        main_layout.addWidget(self.canvas, stretch=3)

    def create_angle_control(self, axis):
        """Creates a slider + entry for one axis."""
        label = QLabel(f"{axis.capitalize()}:")

        slider = QSlider(Qt.Horizontal)
        slider.setRange(-180, 180)
        slider.setValue(0)
        slider.valueChanged.connect(lambda v: self.update_angle(axis, v))

        entry = QLineEdit("0")
        entry.setMaximumWidth(60)
        entry.returnPressed.connect(lambda: self.update_from_entry(axis))

        self.controls[axis] = (slider, entry)

        layout = QHBoxLayout()
        layout.addWidget(label)
        layout.addWidget(slider)
        layout.addWidget(entry)
        return layout

    def populate_ports(self):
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

        self.ax.quiver(0, 0, 0, 1.5, 0, 0, color='r',arrow_length_ratio=0.1)
        self.ax.quiver(0, 0, 0, 0, 1.5, 0, color='g',arrow_length_ratio=0.1)
        self.ax.quiver(0, 0, 0, 0, 0, 1.5, color='b',arrow_length_ratio=0.1)

        self.faces_template = [
            [self.initial_vertices[0], self.initial_vertices[1], self.initial_vertices[2], self.initial_vertices[3]],
            [self.initial_vertices[4], self.initial_vertices[5], self.initial_vertices[6], self.initial_vertices[7]],
            [self.initial_vertices[0], self.initial_vertices[1], self.initial_vertices[5], self.initial_vertices[4]],
            [self.initial_vertices[2], self.initial_vertices[3], self.initial_vertices[7], self.initial_vertices[6]],
            [self.initial_vertices[1], self.initial_vertices[2], self.initial_vertices[6], self.initial_vertices[5]],
            [self.initial_vertices[0], self.initial_vertices[3], self.initial_vertices[7], self.initial_vertices[4]]
        ]

        self.box_poly = Poly3DCollection(self.faces_template, alpha=0.8, edgecolor='k')
        self.box_poly.set_facecolor(['red', 'green', 'blue', 'yellow', 'purple', 'cyan'])
        self.ax.add_collection3d(self.box_poly)

    def rotation_matrix(self):
        roll, pitch, yaw = map(radians, [self.roll, self.pitch, self.yaw])
        Rx = np.array([[1, 0, 0],
                       [0, cos(roll), -sin(roll)],
                       [0, sin(roll), cos(roll)]])
        Ry = np.array([[cos(pitch), 0, sin(pitch)],
                       [0, 1, 0],
                       [-sin(pitch), 0, cos(pitch)]])
        Rz = np.array([[cos(yaw), -sin(yaw), 0],
                       [sin(yaw), cos(yaw), 0],
                       [0, 0, 1]])
        return Rz @ Ry @ Rx

    def update_angle(self, axis, value):
        setattr(self, axis, value)
        _, entry = self.controls[axis]
        entry.setText(str(value))
        self.update_box()

    def update_from_entry(self, axis):
        slider, entry = self.controls[axis]
        try:
            value = max(-180, min(180, int(entry.text())))
            slider.setValue(value)
        except ValueError:
            entry.setText(str(getattr(self, axis)))

    def reset_angles(self):
        for axis in self.controls:
            self.controls[axis][0].setValue(0)

    def update_box(self):
        rotation = self.rotation_matrix()
        rotated_vertices = self.initial_vertices @ rotation.T
        faces = [[rotated_vertices[i] for i in [a, b, c, d]]
                 for a, b, c, d in [(0,1,2,3),(4,5,6,7),(0,1,5,4),
                                    (2,3,7,6),(1,2,6,5),(0,3,7,4)]]
        self.box_poly.set_verts(faces)
        self.canvas.draw_idle()

    def toggle_serial(self):
        if self.serial_button.isChecked():
            port = self.port_combo.currentText()
            if not port or "No ports" in port:
                self.statusBar.showMessage("No COM port selected.", 3000)
                self.serial_button.setChecked(False)
                return

            self.serial_thread = SerialReader(port)
            self.serial_thread.angles_received.connect(self.update_angles_from_serial)
            self.serial_thread.error.connect(lambda e: self.statusBar.showMessage(f"Error: {e}", 5000))
            self.serial_thread.start()

            self.port_combo.setEnabled(False)
            self.refresh_button.setEnabled(False)
            self.serial_button.setText("Stop Serial")
            self.statusBar.showMessage(f"Connected to {port}")
        else:
            if self.serial_thread:
                self.serial_thread.stop()
            self.port_combo.setEnabled(True)
            self.refresh_button.setEnabled(True)
            self.serial_button.setText("Start Serial")
            self.statusBar.showMessage("Serial stopped")

    def update_angles_from_serial(self, roll, pitch, yaw):
        for axis, val in zip(["roll", "pitch", "yaw"], [roll, pitch, yaw]):
            slider, entry = self.controls[axis]
            slider.blockSignals(True)
            slider.setValue(val)
            slider.blockSignals(False)
            entry.setText(str(val))
            setattr(self, axis, val)
        self.update_box()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    viewer = BoxOrientationViewer()
    viewer.show()
    sys.exit(app.exec_())
