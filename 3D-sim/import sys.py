import sys
import serial
from serial.tools import list_ports # To list available COM ports
import math

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSlider, QLabel, QDoubleSpinBox, QPushButton, QComboBox, QLineEdit,
    QMessageBox,
    QOpenGLWidget # <--- MAKE SURE THIS LINE IS PRESENT AND UNCOMMENTED!
)
from PyQt5.QtCore import Qt, QTimer, QPoint, QThread, pyqtSignal # Added QThread, pyqtSignal
from OpenGL.GL import *
from OpenGL.GLU import *

# --- New QThread for Serial Communication ---
class SerialReaderThread(QThread):
    # Define signals to emit data back to the main thread
    data_received = pyqtSignal(float, float, float) # Emits roll, pitch, yaw
    error_occurred = pyqtSignal(str) # Emits error messages
    connection_status = pyqtSignal(bool) # Emits True for connected, False for disconnected

    def __init__(self, port, baudrate, parent=None):
        super().__init__(parent)
        self.port = port
        self.baudrate = baudrate
        self.ser = None
        self._running = True

    def run(self):
        try:
            self.ser = serial.Serial(self.port, self.baudrate, timeout=1) # Set a timeout
            self.ser.flushInput() # Clear input buffer
            self.connection_status.emit(True)
            print(f"Serial port {self.port} opened successfully.")

            while self._running:
                if self.ser.in_waiting > 0:
                    try:
                        line = self.ser.readline().decode('utf-8').strip()
                        if line:
                            # Assuming data format is "roll,pitch,yaw"
                            parts = line.split(',')
                            if len(parts) == 3:
                                roll = float(parts[0])
                                pitch = float(parts[1])
                                yaw = float(parts[2])
                                self.data_received.emit(roll, pitch, yaw)
                                # print(f"Received: Roll={roll}, Pitch={pitch}, Yaw={yaw}") # For debugging
                            else:
                                print(f"Malformed data: {line}")
                        # Add a small sleep to prevent busy-waiting if data is slow
                        self.msleep(10) # Sleep for 10 milliseconds
                    except UnicodeDecodeError:
                        print("Could not decode data (invalid UTF-8).")
                    except ValueError as e:
                        print(f"Error parsing data: {e} - Line: '{line}'")
                    except serial.SerialException as e:
                        self.error_occurred.emit(f"Serial read error: {e}")
                        self._running = False # Stop the loop on critical error
                    except Exception as e:
                        self.error_occurred.emit(f"An unexpected error occurred in serial thread: {e}")
                        self._running = False

        except serial.SerialException as e:
            self.error_occurred.emit(f"Could not open serial port {self.port}: {e}")
            self.connection_status.emit(False)
        except Exception as e:
            self.error_occurred.emit(f"An unexpected error occurred: {e}")
            self.connection_status.emit(False)
        finally:
            if self.ser and self.ser.is_open:
                self.ser.close()
                print(f"Serial port {self.port} closed.")
            self.connection_status.emit(False)
            self.finished.emit() # Signal that the thread has finished its work

    def stop(self):
        self._running = False
        print("Stopping serial thread...")

# --- End of New QThread ---


class OpenGLCubeWidget(QOpenGLWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.roll = 0.0
        self.pitch = 0.0
        self.yaw = 0.0
        self.cube_size = 1.0
        self.background_color = (0.1, 0.1, 0.1, 1.0)

        # Camera parameters
        self.camera_distance = 5.0
        self.camera_pitch = 0.0
        self.camera_yaw = 0.0
        self.center_x = 0.0
        self.center_y = 0.0
        self.center_z = 0.0

        # Mouse interaction variables
        self.last_mouse_pos = QPoint()
        self.is_left_mouse_pressed = False
        self.is_right_mouse_pressed = False

        # Cube vertices and faces (same as before)
        self.vertices = [
            (-0.5, -0.5, -0.5), (0.5, -0.5, -0.5), (0.5, 0.5, -0.5), (-0.5, 0.5, -0.5),
            (-0.5, -0.5, 0.5), (0.5, -0.5, 0.5), (0.5, 0.5, 0.5), (-0.5, 0.5, 0.5)
        ]

        self.faces = [
            (0, 1, 2, 3),  # Back
            (4, 5, 6, 7),  # Front
            (0, 4, 7, 3),  # Left
            (1, 5, 6, 2),  # Right
            (0, 1, 5, 4),  # Bottom
            (2, 3, 7, 6)   # Top
        ]

        # Different colors for each face (RGB)
        self.colors = [
            (1.0, 0.0, 0.0),  # Red - Back
            (0.0, 1.0, 0.0),  # Green - Front
            (0.0, 0.0, 1.0),  # Blue - Left
            (1.0, 1.0, 0.0),  # Yellow - Right
            (1.0, 0.0, 1.0),  # Magenta - Bottom
            (0.0, 1.0, 1.0)   # Cyan - Top
        ]

    def initializeGL(self):
        glEnable(GL_DEPTH_TEST)
        self.set_background_color()

    def set_background_color(self):
        glClearColor(*self.background_color)

    def paintGL(self):
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glLoadIdentity()

        glTranslatef(-self.center_x, -self.center_y, -self.center_z)
        glRotatef(self.camera_pitch, 1.0, 0.0, 0.0)
        glRotatef(self.camera_yaw, 0.0, 1.0, 0.0)
        glTranslatef(0.0, 0.0, -self.camera_distance)

        glRotatef(self.roll, 0.0, 0.0, 1.0)
        glRotatef(self.pitch, 1.0, 0.0, 0.0)
        glRotatef(self.yaw, 0.0, 1.0, 0.0)

        self.draw_cube()

    def resizeGL(self, width, height):
        glViewport(0, 0, width, height)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(45, (width / height) if height else 1, 0.1, 100.0)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()

    def set_orientation(self, roll, pitch, yaw):
        self.roll = roll
        self.pitch = pitch
        self.yaw = yaw
        self.update() # Trigger repaint

    def set_cube_size(self, size):
        self.cube_size = size
        self.update()

    def set_dark_background(self, is_dark):
        if is_dark:
            self.background_color = (0.1, 0.1, 0.1, 1.0)
        else:
            self.background_color = (0.7, 0.7, 0.7, 1.0)
        self.set_background_color()
        self.update()

    def reset_view(self):
        self.camera_distance = 5.0
        self.camera_pitch = 0.0
        self.camera_yaw = 0.0
        self.center_x = 0.0
        self.center_y = 0.0
        self.center_z = 0.0
        self.update()

    def draw_cube(self):
        glPushMatrix()
        glScalef(self.cube_size, self.cube_size, self.cube_size)

        glBegin(GL_QUADS)
        for i, face in enumerate(self.faces):
            glColor3fv(self.colors[i])
            for vertex_index in face:
                glVertex3fv(self.vertices[vertex_index])
        glEnd()
        glPopMatrix()

    # --- Mouse Event Handlers for Camera Control ---
    def mousePressEvent(self, event):
        self.last_mouse_pos = event.pos()
        if event.button() == Qt.LeftButton:
            self.is_left_mouse_pressed = True
        elif event.button() == Qt.RightButton:
            self.is_right_mouse_pressed = True

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.is_left_mouse_pressed = False
        elif event.button() == Qt.RightButton:
            self.is_right_mouse_pressed = False

    def mouseMoveEvent(self, event):
        if self.is_left_mouse_pressed:
            delta_x = float(event.pos().x() - self.last_mouse_pos.x())
            delta_y = float(event.pos().y() - self.last_mouse_pos.y())

            self.camera_yaw += delta_x * 0.5
            self.camera_pitch += delta_y * 0.5

            if self.camera_pitch > 90.0: self.camera_pitch = 90.0
            if self.camera_pitch < -90.0: self.camera_pitch = -90.0

            self.update()
        elif self.is_right_mouse_pressed:
            delta_x = float(event.pos().x() - self.last_mouse_pos.x())
            delta_y = float(event.pos().y() - self.last_mouse_pos.y())

            pan_speed = self.camera_distance * 0.002

            yaw_rad = math.radians(self.camera_yaw)
            pitch_rad = math.radians(self.camera_pitch)

            right_x = math.cos(yaw_rad)
            right_z = -math.sin(yaw_rad)

            self.center_x -= delta_x * pan_speed * right_x
            self.center_z -= delta_x * pan_speed * right_z

            self.center_y += delta_y * pan_speed

            self.update()

        self.last_mouse_pos = event.pos()


    def wheelEvent(self, event):
        delta_zoom = event.angleDelta().y() / 120.0

        zoom_factor = 1.05
        if delta_zoom > 0:
            self.camera_distance /= zoom_factor
        else:
            self.camera_distance *= zoom_factor

        self.camera_distance = max(0.5, min(50.0, self.camera_distance))

        self.update()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("3D Cube Orientation & View GUI with Serial Input")
        self.setGeometry(100, 100, 1200, 700) # Wider window

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # Control Panel (Left Side)
        control_panel_layout = QVBoxLayout()
        main_layout.addLayout(control_panel_layout, 1)

        # --- Serial Port Controls ---
        serial_group_label = QLabel("<b>Serial Port Control</b>")
        control_panel_layout.addWidget(serial_group_label)

        # COM Port Selection
        com_port_layout = QHBoxLayout()
        com_port_layout.addWidget(QLabel("COM Port:"))
        self.com_port_combo = QComboBox()
        self.populate_com_ports() # Populate dropdown with available ports
        com_port_layout.addWidget(self.com_port_combo)
        control_panel_layout.addLayout(com_port_layout)

        # Baud Rate Input
        baud_rate_layout = QHBoxLayout()
        baud_rate_layout.addWidget(QLabel("Baud Rate:"))
        self.baud_rate_input = QLineEdit("115200") # Default baud rate
        baud_rate_layout.addWidget(self.baud_rate_input)
        control_panel_layout.addLayout(baud_rate_layout)

        # Connect/Disconnect Buttons
        serial_buttons_layout = QHBoxLayout()
        self.connect_button = QPushButton("Connect")
        self.connect_button.clicked.connect(self.start_serial_connection)
        serial_buttons_layout.addWidget(self.connect_button)

        self.disconnect_button = QPushButton("Disconnect")
        self.disconnect_button.clicked.connect(self.stop_serial_connection)
        self.disconnect_button.setEnabled(False) # Initially disabled
        serial_buttons_layout.addWidget(self.disconnect_button)
        control_panel_layout.addLayout(serial_buttons_layout)

        self.serial_status_label = QLabel("Status: Disconnected")
        control_panel_layout.addWidget(self.serial_status_label)

        control_panel_layout.addSpacing(20) # Add some space

        # --- Cube Control Sliders (Original) ---
        cube_control_group_label = QLabel("<b>Cube Orientation & Size</b>")
        control_panel_layout.addWidget(cube_control_group_label)

        control_panel_layout.addWidget(QLabel("Cube Roll (Z-axis):"))
        self.roll_slider = QSlider(Qt.Horizontal)
        self.roll_slider.setRange(-180, 180)
        self.roll_slider.setValue(0)
        self.roll_slider.setTickPosition(QSlider.TicksBelow)
        self.roll_slider.setTickInterval(30)
        # self.roll_slider.valueChanged.connect(self.update_cube_orientation) # Connect to serial data instead
        self.roll_slider.setEnabled(False) # Disable manual control if serial is active
        control_panel_layout.addWidget(self.roll_slider)

        control_panel_layout.addWidget(QLabel("Cube Pitch (X-axis):"))
        self.pitch_slider = QSlider(Qt.Horizontal)
        self.pitch_slider.setRange(-180, 180)
        self.pitch_slider.setValue(0)
        self.pitch_slider.setTickPosition(QSlider.TicksBelow)
        self.pitch_slider.setTickInterval(30)
        # self.pitch_slider.valueChanged.connect(self.update_cube_orientation)
        self.pitch_slider.setEnabled(False)
        control_panel_layout.addWidget(self.pitch_slider)

        control_panel_layout.addWidget(QLabel("Cube Yaw (Y-axis):"))
        self.yaw_slider = QSlider(Qt.Horizontal)
        self.yaw_slider.setRange(-180, 180)
        self.yaw_slider.setValue(0)
        self.yaw_slider.setTickPosition(QSlider.TicksBelow)
        self.yaw_slider.setTickInterval(30)
        # self.yaw_slider.valueChanged.connect(self.update_cube_orientation)
        self.yaw_slider.setEnabled(False)
        control_panel_layout.addWidget(self.yaw_slider)

        # Cube Size SpinBox
        control_panel_layout.addWidget(QLabel("Cube Size:"))
        self.cube_size_spinbox = QDoubleSpinBox()
        self.cube_size_spinbox.setRange(0.1, 5.0)
        self.cube_size_spinbox.setSingleStep(0.1)
        self.cube_size_spinbox.setValue(1.0)
        self.cube_size_spinbox.valueChanged.connect(self.update_cube_size)
        control_panel_layout.addWidget(self.cube_size_spinbox)

        # Reset Cube Button
        reset_cube_button = QPushButton("Reset Cube Orientation & Size")
        reset_cube_button.clicked.connect(self.reset_cube_values)
        control_panel_layout.addWidget(reset_cube_button)

        # Reset View Button
        reset_view_button = QPushButton("Reset Camera View")
        reset_view_button.clicked.connect(self.reset_camera_view)
        control_panel_layout.addWidget(reset_view_button)

        control_panel_layout.addStretch(1)

        # OpenGL Widget (Right Side)
        self.opengl_widget = OpenGLCubeWidget(self)
        main_layout.addWidget(self.opengl_widget, 3)

        # Serial Thread instance (will be created on connect)
        self.serial_thread = None

        # Initial update
        self.update_cube_orientation(0, 0, 0) # Set initial cube orientation to 0
        self.update_cube_size()

    def populate_com_ports(self):
        ports = list_ports.comports()
        self.com_port_combo.clear()
        if not ports:
            self.com_port_combo.addItem("No COM Ports Found")
            self.connect_button.setEnabled(False)
        else:
            for port in ports:
                self.com_port_combo.addItem(port.device)
            self.connect_button.setEnabled(True)

    # Modified update_cube_orientation to accept direct values (from serial)
    def update_cube_orientation(self, roll, pitch, yaw):
        self.roll_slider.setValue(int(roll)) # Update slider visuals
        self.pitch_slider.setValue(int(pitch))
        self.yaw_slider.setValue(int(yaw))
        self.opengl_widget.set_orientation(roll, pitch, yaw)

    def update_cube_size(self):
        size = self.cube_size_spinbox.value()
        self.opengl_widget.set_cube_size(size)

    def reset_cube_values(self):
        self.roll_slider.setValue(0)
        self.pitch_slider.setValue(0)
        self.yaw_slider.setValue(0)
        self.cube_size_spinbox.setValue(1.0)
        self.update_cube_orientation(0, 0, 0) # Explicitly update the cube

    def reset_camera_view(self):
        self.opengl_widget.reset_view()

    def start_serial_connection(self):
        port = self.com_port_combo.currentText()
        try:
            baudrate = int(self.baud_rate_input.text())
        except ValueError:
            QMessageBox.critical(self, "Invalid Baud Rate", "Please enter a valid integer for Baud Rate.")
            return

        if port == "No COM Ports Found" or not port:
            QMessageBox.warning(self, "No Port Selected", "Please select a valid COM port.")
            return

        if self.serial_thread and self.serial_thread.isRunning():
            QMessageBox.information(self, "Already Connected", "Serial port is already open.")
            return

        self.serial_thread = SerialReaderThread(port, baudrate)
        self.serial_thread.data_received.connect(self.update_cube_orientation)
        self.serial_thread.error_occurred.connect(self.show_serial_error)
        self.serial_thread.connection_status.connect(self.handle_connection_status)
        self.serial_thread.finished.connect(self.serial_thread_finished) # Connect to cleanup
        self.serial_thread.start()

        self.connect_button.setEnabled(False)
        self.disconnect_button.setEnabled(True)
        self.serial_status_label.setText(f"Status: Connecting to {port}...")
        # Disable sliders when serial is active
        self.roll_slider.setEnabled(False)
        self.pitch_slider.setEnabled(False)
        self.yaw_slider.setEnabled(False)


    def stop_serial_connection(self):
        if self.serial_thread and self.serial_thread.isRunning():
            self.serial_thread.stop()
            self.serial_thread.wait() # Wait for the thread to finish cleanly
        else:
            QMessageBox.information(self, "Not Connected", "Serial port is not active.")

        self.connect_button.setEnabled(True)
        self.disconnect_button.setEnabled(False)
        self.serial_status_label.setText("Status: Disconnected")
        self.serial_thread = None # Clear thread reference
        # Enable sliders for manual control again
        self.roll_slider.setEnabled(True)
        self.pitch_slider.setEnabled(True)
        self.yaw_slider.setEnabled(True)

    def handle_connection_status(self, connected):
        if connected:
            self.serial_status_label.setText(f"Status: Connected to {self.serial_thread.port}")
        else:
            self.serial_status_label.setText(f"Status: Disconnected")
            self.stop_serial_connection() # Ensure GUI elements are reset

    def show_serial_error(self, message):
        QMessageBox.critical(self, "Serial Port Error", message)
        self.stop_serial_connection() # Ensure disconnection on error

    def serial_thread_finished(self):
        print("Serial thread has terminated.")
        self.stop_serial_connection() # Reset GUI even if thread finished on its own

    # --- Override closeEvent to ensure thread is stopped on exit ---
    def closeEvent(self, event):
        if self.serial_thread and self.serial_thread.isRunning():
            self.serial_thread.stop()
            self.serial_thread.wait(2000) # Give it 2 seconds to stop
            if self.serial_thread.isRunning():
                print("Warning: Serial thread did not terminate gracefully.")
                # Force terminate if it's stuck (use with caution)
                # self.serial_thread.terminate()
                # self.serial_thread.wait()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow() # Using MainWindow as per our previous structure
    window.show()
    sys.exit(app.exec_())