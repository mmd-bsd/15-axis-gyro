import sys
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QSlider, QLabel, QDoubleSpinBox, QGroupBox)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QOpenGLShader, QOpenGLShaderProgram, QOpenGLVersionProfile
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSlider, QLabel, QDoubleSpinBox, QPushButton, QOpenGLWidget)
import numpy as np
import math

class GLWidget(QOpenGLWidget):
    def __init__(self, parent=None):
        super(GLWidget, self).__init__(parent)
        
        self.roll = 0
        self.pitch = 0
        self.yaw = 0
        self.cube_size = [1.0, 1.0, 1.0]
        
        # Colors for each face of the cube (R, G, B, A)
        self.face_colors = [
            (1.0, 0.0, 0.0, 1.0),   # Red - Front
            (0.0, 1.0, 0.0, 1.0),   # Green - Back
            (0.0, 0.0, 1.0, 1.0),   # Blue - Right
            (1.0, 1.0, 0.0, 1.0),   # Yellow - Left
            (1.0, 0.0, 1.0, 1.0),   # Magenta - Top
            (0.0, 1.0, 1.0, 1.0)    # Cyan - Bottom
        ]
        
        self.shader_program = None
        self.vao = None
        self.vbo = None
        self.setMinimumSize(400, 400)
        
    def initializeGL(self):
        # Initialize OpenGL functions
        from OpenGL import GL as gl
        
        # Set up OpenGL version
        version_profile = QOpenGLVersionProfile()
        version_profile.setVersion(3, 3)
        
        # Initialize OpenGL context
        self.gl = self.context().versionFunctions(version_profile)
        self.gl.initializeOpenGLFunctions()
        
        gl.glClearColor(0.1, 0.1, 0.1, 1.0)  # Dark background
        gl.glEnable(gl.GL_DEPTH_TEST)
        
        # Initialize shaders
        self.init_shaders()
        
        # Initialize cube data
        self.init_cube_data()
        
    def init_shaders(self):
        vertex_shader = """
        #version 330 core
        layout(location = 0) in vec3 position;
        layout(location = 1) in vec4 color;
        
        uniform mat4 model;
        uniform mat4 view;
        uniform mat4 projection;
        
        out vec4 frag_color;
        
        void main() {
            gl_Position = projection * view * model * vec4(position, 1.0);
            frag_color = color;
        }
        """
        
        fragment_shader = """
        #version 330 core
        in vec4 frag_color;
        out vec4 out_color;
        
        void main() {
            out_color = frag_color;
        }
        """
        
        self.shader_program = QOpenGLShaderProgram(self)
        
        # Add vertex shader
        if not self.shader_program.addShaderFromSourceCode(QOpenGLShader.Vertex, vertex_shader):
            print("Vertex shader compilation failed:", self.shader_program.log())
        
        # Add fragment shader
        if not self.shader_program.addShaderFromSourceCode(QOpenGLShader.Fragment, fragment_shader):
            print("Fragment shader compilation failed:", self.shader_program.log())
        
        if not self.shader_program.link():
            print("Shader program linking failed:", self.shader_program.log())
        
    def init_cube_data(self):
        from OpenGL import GL as gl
        
        # Cube vertices and colors
        vertices = []
        colors = []
        
        # Define the 6 faces of the cube
        # Each face has 2 triangles (6 vertices)
        face_vertices = [
            # Front face
            [ [1, 1, 1], [-1, 1, 1], [-1, -1, 1], [1, 1, 1], [-1, -1, 1], [1, -1, 1] ],
            # Back face
            [ [1, 1, -1], [-1, -1, -1], [-1, 1, -1], [1, 1, -1], [1, -1, -1], [-1, -1, -1] ],
            # Right face
            [ [1, 1, -1], [1, 1, 1], [1, -1, 1], [1, 1, -1], [1, -1, 1], [1, -1, -1] ],
            # Left face
            [ [-1, 1, -1], [-1, -1, 1], [-1, 1, 1], [-1, 1, -1], [-1, -1, -1], [-1, -1, 1] ],
            # Top face
            [ [1, 1, -1], [-1, 1, -1], [-1, 1, 1], [1, 1, -1], [-1, 1, 1], [1, 1, 1] ],
            # Bottom face
            [ [1, -1, -1], [-1, -1, 1], [-1, -1, -1], [1, -1, -1], [1, -1, 1], [-1, -1, 1] ]
        ]
        
        for i, face in enumerate(face_vertices):
            for vertex in face:
                # Scale vertices by cube size
                scaled_vertex = [
                    vertex[0] * self.cube_size[0] * 0.5,
                    vertex[1] * self.cube_size[1] * 0.5,
                    vertex[2] * self.cube_size[2] * 0.5
                ]
                vertices.extend(scaled_vertex)
                colors.extend(self.face_colors[i])
        
        vertices = np.array(vertices, dtype=np.float32)
        colors = np.array(colors, dtype=np.float32)
        
        # Create VAO and VBO
        self.vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self.vao)
        
        # Vertex positions
        self.vbo = gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes + colors.nbytes, None, gl.GL_STATIC_DRAW)
        gl.glBufferSubData(gl.GL_ARRAY_BUFFER, 0, vertices.nbytes, vertices)
        gl.glBufferSubData(gl.GL_ARRAY_BUFFER, vertices.nbytes, colors.nbytes, colors)
        
        # Position attribute
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(0, 3, gl.GL_FLOAT, gl.GL_FALSE, 0, None)
        
        # Color attribute
        gl.glEnableVertexAttribArray(1)
        gl.glVertexAttribPointer(1, 4, gl.GL_FLOAT, gl.GL_FALSE, 0, ctypes.c_void_p(vertices.nbytes))
        
        gl.glBindVertexArray(0)
        
    def resizeGL(self, width, height):
        from OpenGL import GL as gl
        gl.glViewport(0, 0, width, height)
        
    def paintGL(self):
        from OpenGL import GL as gl
        
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        
        if not self.shader_program:
            return
            
        self.shader_program.bind()
        
        # Projection matrix
        projection = np.eye(4, dtype=np.float32)
        aspect = self.width() / float(self.height())
        fov = math.radians(45.0)
        near, far = 0.1, 100.0
        top = near * math.tan(fov * 0.5)
        right = top * aspect
        
        projection[0, 0] = near / right
        projection[1, 1] = near / top
        projection[2, 2] = -(far + near) / (far - near)
        projection[2, 3] = -2.0 * far * near / (far - near)
        projection[3, 2] = -1.0
        projection[3, 3] = 0.0
        
        # View matrix (camera)
        view = np.eye(4, dtype=np.float32)
        eye = np.array([3.0, 3.0, 3.0], dtype=np.float32)
        target = np.array([0.0, 0.0, 0.0], dtype=np.float32)
        up = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        
        zaxis = (eye - target) / np.linalg.norm(eye - target)
        xaxis = np.cross(up, zaxis) / np.linalg.norm(np.cross(up, zaxis))
        yaxis = np.cross(zaxis, xaxis)
        
        view[0, 0:3] = xaxis
        view[1, 0:3] = yaxis
        view[2, 0:3] = zaxis
        view[0:3, 3] = [-np.dot(xaxis, eye), -np.dot(yaxis, eye), -np.dot(zaxis, eye)]
        
        # Model matrix (cube transformations)
        model = np.eye(4, dtype=np.float32)
        
        # Apply rotations (in order: roll, pitch, yaw)
        roll = math.radians(self.roll)
        pitch = math.radians(self.pitch)
        yaw = math.radians(self.yaw)
        
        # Roll (X-axis)
        roll_mat = np.eye(4, dtype=np.float32)
        roll_mat[1, 1] = math.cos(roll)
        roll_mat[1, 2] = -math.sin(roll)
        roll_mat[2, 1] = math.sin(roll)
        roll_mat[2, 2] = math.cos(roll)
        
        # Pitch (Y-axis)
        pitch_mat = np.eye(4, dtype=np.float32)
        pitch_mat[0, 0] = math.cos(pitch)
        pitch_mat[0, 2] = math.sin(pitch)
        pitch_mat[2, 0] = -math.sin(pitch)
        pitch_mat[2, 2] = math.cos(pitch)
        
        # Yaw (Z-axis)
        yaw_mat = np.eye(4, dtype=np.float32)
        yaw_mat[0, 0] = math.cos(yaw)
        yaw_mat[0, 1] = -math.sin(yaw)
        yaw_mat[1, 0] = math.sin(yaw)
        yaw_mat[1, 1] = math.cos(yaw)
        
        model = np.dot(model, yaw_mat)
        model = np.dot(model, pitch_mat)
        model = np.dot(model, roll_mat)
        
        # Set uniforms
        self.shader_program.setUniformValue("projection", projection.flatten('F'))
        self.shader_program.setUniformValue("view", view.flatten('F'))
        self.shader_program.setUniformValue("model", model.flatten('F'))
        
        # Draw cube
        gl.glBindVertexArray(self.vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 36)
        gl.glBindVertexArray(0)
        
        self.shader_program.release()
        
    def set_orientation(self, roll, pitch, yaw):
        self.roll = roll
        self.pitch = pitch
        self.yaw = yaw
        self.update()
        
    def set_cube_size(self, x, y, z):
        self.cube_size = [x, y, z]
        # Reinitialize cube data with new size
        self.init_cube_data()
        self.update()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("3D Cube Orientation Viewer")
        self.setGeometry(100, 100, 800, 600)
        
        # Create central widget and layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        
        # Create OpenGL widget
        self.gl_widget = GLWidget()
        main_layout.addWidget(self.gl_widget, 1)
        
        # Create control panel
        control_panel = QWidget()
        control_layout = QVBoxLayout(control_panel)
        control_layout.setAlignment(Qt.AlignTop)
        
        # Orientation controls
        orientation_group = QGroupBox("Orientation")
        orientation_layout = QVBoxLayout()
        
        self.roll_slider = self.create_slider("Roll (X-axis):", -180, 180, 0, orientation_layout)
        self.pitch_slider = self.create_slider("Pitch (Y-axis):", -180, 180, 0, orientation_layout)
        self.yaw_slider = self.create_slider("Yaw (Z-axis):", -180, 180, 0, orientation_layout)
        
        orientation_group.setLayout(orientation_layout)
        control_layout.addWidget(orientation_group)
        
        # Size controls
        size_group = QGroupBox("Cube Size")
        size_layout = QVBoxLayout()
        
        self.x_size_spin = self.create_size_control("X Size:", 0.1, 5.0, 1.0, size_layout)
        self.y_size_spin = self.create_size_control("Y Size:", 0.1, 5.0, 1.0, size_layout)
        self.z_size_spin = self.create_size_control("Z Size:", 0.1, 5.0, 1.0, size_layout)
        
        size_group.setLayout(size_layout)
        control_layout.addWidget(size_group)
        
        main_layout.addWidget(control_panel)
        
        # Connect signals
        self.roll_slider.valueChanged.connect(self.update_orientation)
        self.pitch_slider.valueChanged.connect(self.update_orientation)
        self.yaw_slider.valueChanged.connect(self.update_orientation)
        
        self.x_size_spin.valueChanged.connect(self.update_size)
        self.y_size_spin.valueChanged.connect(self.update_size)
        self.z_size_spin.valueChanged.connect(self.update_size)
        
    def create_slider(self, label_text, min_val, max_val, init_val, layout):
        label = QLabel(label_text)
        layout.addWidget(label)
        
        slider = QSlider(Qt.Horizontal)
        slider.setRange(min_val, max_val)
        slider.setValue(init_val)
        layout.addWidget(slider)
        
        value_label = QLabel(str(init_val))
        value_label.setAlignment(Qt.AlignCenter)
        slider.valueChanged.connect(lambda v: value_label.setText(str(v)))
        layout.addWidget(value_label)
        
        return slider
        
    def create_size_control(self, label_text, min_val, max_val, init_val, layout):
        h_layout = QHBoxLayout()
        label = QLabel(label_text)
        h_layout.addWidget(label)
        
        spin_box = QDoubleSpinBox()
        spin_box.setRange(min_val, max_val)
        spin_box.setValue(init_val)
        spin_box.setSingleStep(0.1)
        h_layout.addWidget(spin_box)
        
        layout.addLayout(h_layout)
        return spin_box
        
    def update_orientation(self):
        roll = self.roll_slider.value()
        pitch = self.pitch_slider.value()
        yaw = self.yaw_slider.value()
        self.gl_widget.set_orientation(roll, pitch, yaw)
        
    def update_size(self):
        x = self.x_size_spin.value()
        y = self.y_size_spin.value()
        z = self.z_size_spin.value()
        self.gl_widget.set_cube_size(x, y, z)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())