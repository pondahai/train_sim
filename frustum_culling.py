import numpy as np
from OpenGL.GL import glGetFloatv, GL_MODELVIEW_MATRIX, GL_PROJECTION_MATRIX
from ctypes import c_float

class Frustum:
    def __init__(self):
        self.planes = np.zeros((6, 4), dtype=np.float32)
        self._plane_list = [(0.0, 0.0, 0.0, 0.0)] * 6

    def update(self):
        """
        Extracts frustum planes from the current OpenGL ModelView and Projection matrices.
        """
        # Use ctypes to ensure we get a flat list of floats
        proj_buffer = (c_float * 16)()
        modl_buffer = (c_float * 16)()
        glGetFloatv(GL_PROJECTION_MATRIX, proj_buffer)
        glGetFloatv(GL_MODELVIEW_MATRIX, modl_buffer)
        
        # Convert to numpy arrays (Column-Major in memory -> Mathematical Matrix)
        P = np.array(proj_buffer, dtype=np.float32).reshape((4,4), order='F')
        M = np.array(modl_buffer, dtype=np.float32).reshape((4,4), order='F')
        
        # Clip Matrix
        clip = np.dot(P, M)
        
        # Extract planes
        # Left:   w + x > 0
        self.planes[0] = clip[3] + clip[0]
        # Right:  w - x > 0
        self.planes[1] = clip[3] - clip[0]
        # Bottom: w + y > 0
        self.planes[2] = clip[3] + clip[1]
        # Top:    w - y > 0
        self.planes[3] = clip[3] - clip[1]
        # Near:   w + z > 0
        self.planes[4] = clip[3] + clip[2]
        # Far:    w - z > 0
        self.planes[5] = clip[3] - clip[2]
        
        # Normalize planes
        lengths = np.linalg.norm(self.planes[:, :3], axis=1, keepdims=True)
        self.planes /= np.where(lengths > 1e-6, lengths, 1.0)

        # Plain Python floats: much faster than indexing the numpy array per object
        self._plane_list = [tuple(plane) for plane in self.planes.tolist()]

    def is_sphere_visible(self, x, y, z, radius):
        """
        Checks if a sphere is within the frustum.
        """
        # Add a small safety margin
        margin = 2.0 # Increased margin for safety
        threshold = -radius - margin

        for a, b, c, d in self._plane_list:
            if a * x + b * y + c * z + d < threshold:
                return False
        return True

    def is_point_visible(self, x, y, z):
        for a, b, c, d in self._plane_list:
            if a * x + b * y + c * z + d < 0:
                return False
        return True
