# scene_editor.py
import sys
import os
import time # 用於計算 dt
import json # <--- 新增导入
from concurrent.futures import ThreadPoolExecutor
# --- 新增：導入剪貼簿 ---
from PyQt5 import QtWidgets
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QSplitter,
    QTableWidget, QTableWidgetItem, QAbstractItemView, QHeaderView,
    QVBoxLayout, QSizePolicy, QMenuBar, QAction, QMessageBox, QStatusBar,
    QDockWidget, QFileDialog  # 用於可停靠視窗
)
# --- 新增：導入 KeySequence ---
from PyQt5.QtCore import Qt, pyqtSignal, QPoint, QTimer, QStandardPaths, QUrl, pyqtSlot # QTimer 用於預覽更新
from PyQt5.QtOpenGL import QGLWidget
# --- 新增：導入 Clipboard 和 KeySequence ---
from PyQt5.QtGui import QDesktopServices, QFont, QFontMetrics, QCursor, QKeySequence, QClipboard # QCursor 用於滑鼠鎖定
from OpenGL.GL import *
from OpenGL.GLU import *
import pygame
import numpy as math # 保持一致性
import numpy as np # 方便使用 np

# --- Import Shared Modules ---
# (確保這些模組存在且路徑正確)
import scene_parser
import renderer
import minimap_renderer
import texture_loader
import web_export
from scene_parser import Scene
from sound_system import SoundSystem
from camera import Camera # 用於 3D 預覽攝影機

# ## Keep profiler if used
# import cProfile
# import pstats
# profiler = cProfile.Profile()
# profiler.enable()

# --- Constants ---
SCENE_FILE = "scene.txt"
EDITOR_WINDOW_TITLE = "Tram Scene Editor"
INITIAL_WINDOW_WIDTH = 1200
INITIAL_WINDOW_HEIGHT = 600
EDITOR_COORD_COLOR = (205, 205, 20, 200)
EDITOR_COORD_FONT_SIZE = 18
EDITOR_LABEL_OFFSET_X = 5
EDITOR_LABEL_OFFSET_Y = 3

# --- 3D 預覽視窗常數 ---
PREVIEW_UPDATE_INTERVAL = 80 # ms 
PREVIEW_MOVE_SPEED = 3.0 # units per second
PREVIEW_MOUSE_SENSITIVITY = 0.1
PREVIEW_ACCEL_FACTOR = 12.0 # Shift 加速倍率

# --- Minimap OpenGL Widget ---
# import cProfile
# import pstats
# profiler = cProfile.Profile()
# profiler.enable()

# --- Constants ---
SCENE_FILE = "scene.txt"
EDITOR_WINDOW_TITLE = "Tram Scene Editor"
INITIAL_WINDOW_WIDTH = 1200
INITIAL_WINDOW_HEIGHT = 600
EDITOR_COORD_COLOR = (205, 205, 20, 200)
EDITOR_COORD_FONT_SIZE = 18
EDITOR_LABEL_OFFSET_X = 5
EDITOR_LABEL_OFFSET_Y = 3

# --- 3D 預覽視窗常數 ---
PREVIEW_UPDATE_INTERVAL = 80 # ms 
PREVIEW_MOVE_SPEED = 3.0 # units per second
PREVIEW_MOUSE_SENSITIVITY = 0.1
PREVIEW_ACCEL_FACTOR = 12.0 # Shift 加速倍率

# --- Minimap OpenGL Widget ---
class MinimapGLWidget(QGLWidget):
    """Custom OpenGL Widget for rendering the scene preview."""
    glInitialized = pyqtSignal()
    # scene_editor.py -> class MinimapGLWidget
    center3DPreviewAt = pyqtSignal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene_data = None
        self._view_center_x = 0.0
        self._view_center_z = 0.0
        self._view_range = minimap_renderer.DEFAULT_MINIMAP_RANGE
        self._min_range = minimap_renderer.MINIMAP_MIN_RANGE
        self._max_range = minimap_renderer.MINIMAP_MAX_RANGE
        self._zoom_factor = minimap_renderer.MINIMAP_ZOOM_FACTOR
        self._is_dragging = False
        self._last_mouse_pos = QPoint()
        self.setFocusPolicy(Qt.StrongFocus)
        self._coord_font = None
        self._highlight_line_numbers = set() # 使用集合
        try:
            if pygame.font.get_init():
                self._coord_font = pygame.font.SysFont(None, EDITOR_COORD_FONT_SIZE)
        except Exception as e:
            print(f"Minimap Warning: Failed to create coordinate font: {e}")
            
        self._line_to_focus_on = -1 # 新增状态：存储请求定位的行号
        self._trigger_focus_on_paint = False # 新增状态：标记是否需要在下次绘制时执行定位
        self.zoom_end_timer = QTimer(self)
        self.zoom_end_timer.setSingleShot(True) # 確保是單次觸發
        self.zoom_end_timer.timeout.connect(self.endZooming)
        
        self._potential_drag_start_pos = None # 新增：记录潜在拖拽的起始位置
        self.DRAG_START_THRESHOLD = 5 # 移动多少像素才算开始拖拽 (可调整)

        # --- 滑鼠位置追蹤：顯示指標世界座標/經緯度，並供 OSM 生成帶入 ---
        self.setMouseTracking(True)
        self._mouse_world_pos = None       # 指標目前位置（離開 widget 時清空，控制顯示）
        self._last_mouse_world_pos = None  # 最後一次指標位置（保留，供對話框帶入）

#         self._current_f7_tuning_target_table_row = -1 # <--- 新增屬性，存儲0-based表格行索引
        self._f7_target_line_identifier = -1
        
    def request_focus_on_line(self, line_number: int):
        """当表格请求小地图定位到场景文件中的某一行时调用此方法。"""
#         print(f"MinimapGLWidget: Received request to focus on line {line_number}") # Debug
        self._line_to_focus_on = line_number
        self._trigger_focus_on_paint = True # 标记在下次绘制时执行聚焦
        self.set_highlight_targets({line_number}) # 同时也设置高亮
        # 如果 self.set_highlight_targets 内部没有调用 self.update()，则需要在这里调用
        # 假设 set_highlight_targets 已经处理了 update()
        self.update()
    
    def initializeGL(self):
        r, g, b, a = minimap_renderer.EDITOR_BG_COLOR
        glClearColor(r, g, b, a)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        self.glInitialized.emit()

    def resizeGL(self, w, h):
        pass # Viewport set in paintGL

    @pyqtSlot(int) # 確保導入 pyqtSlot from PyQt5.QtCore
    def update_f7_tuning_target(self, table_row_index_0_based: int):
        """
        槽函數，由 SceneEditorWindow (間接由 SceneTableWidget) 調用，
        用於更新當前F7微調模式的目標物件的行標識符。

        Args:
            table_row_index_0_based: F7模式目標在表格中的0-based行索引。
                                     如果為 -1，表示退出F7模式。
        """
        new_target_identifier = -1 # 預設為無效/退出模式

        if table_row_index_0_based != -1:
            # --- 關鍵轉換邏輯 ---
            # 假設：
            # 1. F7微調模式主要針對根場景中的物件。
            # 2. 根場景物件的 line_identifier 就是它們在原始 scene.txt 中的 1-based 行號。
            # 3. SceneTableWidget 發射的 table_row_index_0_based 直接對應這個原始行號的 0-based 版本。
            # 因此，我們將 0-based 的表格行索引轉換為 1-based 的行號標識符。
            new_target_identifier = table_row_index_0_based + 1
            # --------------------
            # !! 如果你的 line_identifier 方案更複雜（例如全局連續行號，或包含檔名），
            # !! 那麼這裡的轉換邏輯需要相應調整，以確保 new_target_identifier
            # !! 能與 minimap_renderer.draw_editor_preview 中從 scene.objects
            # !! 取出的 line_identifier 直接進行比較。
            # !! 例如，如果 line_identifier 是全局連續的，並且表格行也與之對應，
            # !! 那麼 table_row_index_0_based + 1 可能仍然適用。
        
        if self._f7_target_line_identifier != new_target_identifier:
            self._f7_target_line_identifier = new_target_identifier
            print(f"DEBUG MinimapGLWidget: F7 tuning target line_identifier (for preview) set to: {self._f7_target_line_identifier}")
            self.update() # 觸發重繪，以便 draw_editor_preview 可以使用新的F7目標信息來更新高亮
        # else:
            # print(f"DEBUG MinimapGLWidget: F7 tuning target unchanged ({self._f7_target_line_identifier}), no repaint triggered by this signal.")


    def paintGL(self):
        glClear(GL_COLOR_BUFFER_BIT)
        w = self.width()
        h = self.height()
        if w == 0 or h == 0:
            return

        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        glOrtho(0.0, float(w), 0.0, float(h), -1.0, 1.0) # Y=0 is bottom in Ortho
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        glViewport(0, 0, w, h)

        # 保存並設定狀態
        glPushAttrib(GL_ENABLE_BIT | GL_CURRENT_BIT | GL_LINE_BIT | GL_POINT_BIT | GL_COLOR_BUFFER_BIT)
        glDisable(GL_DEPTH_TEST)
        glDisable(GL_LIGHTING)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

        line_to_pass_for_focus = -1
        if self._trigger_focus_on_paint and self._line_to_focus_on > 0: # 确保行号有效
            line_to_pass_for_focus = self._line_to_focus_on

        f7_target_for_preview = self._f7_target_line_identifier # 直接使用這個成員變數

        returned_new_cx, returned_new_cz = None, None # 初始化

        try:
            # 調用 minimap_renderer 進行動態繪製
            returned_new_cx, returned_new_cz = minimap_renderer.draw_editor_preview(
                self._scene_data,
                self._view_center_x,
                self._view_center_z,
                self._view_range,
                w, h,
                self._is_dragging,
                highlight_line_nums=self._highlight_line_numbers, # 傳遞集合
                line_to_focus_on=line_to_pass_for_focus,
                f7_tuning_target_line_num=f7_target_for_preview                
            )
        except Exception as e:
            print(f"Error calling draw_editor_preview: {e}")
        finally:
            pass
        
        # 处理定位结果
        focus_action_taken = False
        if returned_new_cx is not None and returned_new_cz is not None and self._trigger_focus_on_paint:
#             print(f"{returned_new_cx} {returned_new_cz}")
            focus_action_taken = True
            center_changed = not (math.isclose(self._view_center_x, returned_new_cx) and \
                                  math.isclose(self._view_center_z, returned_new_cz))
            
            self._view_center_x = returned_new_cx
            self._view_center_z = returned_new_cz
            
            if center_changed:
                # print(f"Minimap focused: New center ({self._view_center_x:.1f}, {self._view_center_z:.1f}) for line {self._line_to_focus_on}") # Debug
                QTimer.singleShot(0, self.update) # 使用新中心重绘
            else:
                # print(f"Minimap focus requested for line {self._line_to_focus_on}, but center did not change.") # Debug
                pass # 中心未变，不需要再次 update
            
        elif self._trigger_focus_on_paint and line_to_pass_for_focus > 0:
            # 如果请求了聚焦，但没有返回有效坐标
            focus_action_taken = True # 尝试过聚焦
            # print(f"Minimap: Could not find locatable element for line {line_to_pass_for_focus} to focus.") # Debug

        if focus_action_taken: # 无论是否成功定位，只要尝试过聚焦，就重置状态
            self._trigger_focus_on_paint = False
            self._line_to_focus_on = -1

        # 繪製中心十字
        glColor3f(1.0, 0.0, 0.0) # 紅色
        glLineWidth(1.0)
        widget_cx = w / 2.0
        widget_cy = h / 2.0
        cross_size = 10
        glBegin(GL_LINES)
        glVertex2f(widget_cx - cross_size, widget_cy)
        glVertex2f(widget_cx + cross_size, widget_cy)
        glVertex2f(widget_cx, widget_cy - cross_size)
        glVertex2f(widget_cx, widget_cy + cross_size)
        glEnd()

        # 繪製座標文字
        if self._coord_font:
            coord_text = f"Center: ({self._view_center_x:.1f}, {self._view_center_z:.1f}) Range: {self._view_range:.1f}"
            try:
                text_surface = self._coord_font.render(coord_text, True, EDITOR_COORD_COLOR)
                text_width = text_surface.get_width()
                text_height = text_surface.get_height()
                # Ortho Y=0 is bottom, so position near top edge
                draw_x = w - text_width - EDITOR_LABEL_OFFSET_X
                draw_y = h - text_height - EDITOR_LABEL_OFFSET_Y
                # Use the shared renderer text drawing function
                renderer._draw_text_texture(text_surface, draw_x, draw_y)

                # 第二行：指標所在世界座標（場景有 latlon 錨點時加上經緯度）
                if self._mouse_world_pos is not None:
                    mx, mz = self._mouse_world_pos
                    mouse_text = f"Mouse: ({mx:.1f}, {mz:.1f})"
                    if self._scene_data is not None and getattr(self._scene_data, "geo_anchor", None):
                        ll = self._scene_data.world_to_latlon(mx, mz)
                        if ll:
                            mouse_text += f"  {ll[0]:.6f}, {ll[1]:.6f}"
                    mouse_surface = self._coord_font.render(mouse_text, True, EDITOR_COORD_COLOR)
                    renderer._draw_text_texture(
                        mouse_surface,
                        w - mouse_surface.get_width() - EDITOR_LABEL_OFFSET_X,
                        draw_y - mouse_surface.get_height() - 2)
            except Exception as e:
                # print(f"渲染中心座標時出錯: {e}") # 減少訊息輸出
                pass

        # 恢復狀態
        glPopAttrib()

    def update_scene(self, scene_object):
        if isinstance(scene_object, Scene) or scene_object is None:
            self._scene_data = scene_object
            self.update() # Trigger repaint
        else:
            print("Editor Minimap received invalid scene data type.")

    def _map_to_world_coords(self, screen_x_in_widget, screen_y_in_widget_gl_style):
        # ... (代码如前一个回复所示) ...
        widget_w = self.width()
        widget_h = self.height()
        if widget_w <= 0 or widget_h <= 0 or abs(self._view_range) < 1e-6:
            return self._view_center_x, self._view_center_z

        scale = min(widget_w, widget_h) / self._view_range

        map_x_gl = screen_x_in_widget
        map_y_gl = screen_y_in_widget_gl_style

        delta_screen_x = map_x_gl - (widget_w / 2.0)
        delta_screen_y = map_y_gl - (widget_h / 2.0)

        world_dx_from_center = -delta_screen_x / scale
        world_dz_from_center =  delta_screen_y / scale

        target_world_x = self._view_center_x + world_dx_from_center
        target_world_z = self._view_center_z + world_dz_from_center
        return target_world_x, target_world_z

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._potential_drag_start_pos = event.pos() # 记录按下的位置
            # 不要在这里设置 _is_dragging 或改变光标，也不要 accept
        super().mousePressEvent(event) # 确保事件能被用于双击判断
        
    def mouseMoveEvent(self, event):
        if self._potential_drag_start_pos is not None and (event.buttons() & Qt.LeftButton): # 左键被按下且有拖拽可能
            if not self._is_dragging: # 如果还没开始拖拽
                # 计算移动距离
                delta = event.pos() - self._potential_drag_start_pos
                if delta.manhattanLength() > self.DRAG_START_THRESHOLD: # 超过阈值才开始拖拽
                    self._is_dragging = True
                    self._last_mouse_pos = self._potential_drag_start_pos # 或者 event.pos()，取决于你希望从哪开始算delta
                                                                      # 使用 _potential_drag_start_pos 更准确
                    self.setCursor(Qt.ClosedHandCursor)
            if self._is_dragging:
                delta = event.pos() - self._last_mouse_pos
                w = self.width()
                h = self.height()
                if w > 0 and h > 0 and self._view_range > 0:
                    # Calculate scale based on the smaller dimension to avoid distortion
                    scale = min(w, h) / self._view_range
                    # world_dx corresponds to change in screen X
                    # world_dz corresponds to change in screen Y (flipped because screen Y down, world Z up)
                    world_dx = delta.x() / scale
                    world_dz = delta.y() / scale # 
                    self._view_center_x += world_dx
                    self._view_center_z += world_dz
                self._last_mouse_pos = event.pos()
                if not self.zoom_end_timer.isActive(): # 避免在快速缩放时也因为微小移动而调用
                    self.update() # Trigger repaint

        # --- 更新指標世界座標（顯示用 + 供 OSM 對話框帶入） ---
        screen_y_gl = self.height() - event.pos().y()
        self._mouse_world_pos = self._map_to_world_coords(event.pos().x(), screen_y_gl)
        self._last_mouse_world_pos = self._mouse_world_pos
        if not self._is_dragging and not self.zoom_end_timer.isActive():
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._mouse_world_pos = None
        self.update()
        super().leaveEvent(event)

    def get_last_mouse_world_pos(self):
        """最後一次指標所指的世界座標 (wx, wz)，從未進入過則為 None。"""
        return self._last_mouse_world_pos

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self._is_dragging:
                self._is_dragging = False
                self.setCursor(Qt.ArrowCursor)
                if not self.zoom_end_timer.isActive(): # 避免缩放刚结束时的release也触发update
                    self.update() # 更新一次以显示最终状态和普通光标
            self._potential_drag_start_pos = None # 重置
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event): # 这个方法保持不变
        if event.button() == Qt.LeftButton:
#             print(f"MinimapGLWidget: Left Button Double Clicked at {event.pos()}")
            screen_y_gl = self.height() - event.pos().y()
            world_x, world_z = self._map_to_world_coords(event.pos().x(), screen_y_gl)
#             print(f"MinimapGLWidget: Calculated world coords ({world_x:.1f}, {world_z:.1f})")
            self.center3DPreviewAt.emit(world_x, world_z)
#             print(f"MinimapGLWidget: Emitted center3DPreviewAt")
            event.accept() # 双击事件我们确实处理了
        else:
            super().mouseDoubleClickEvent(event)
            
    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        factor = 1.0
        if delta > 0:
            factor = 1.0 / self._zoom_factor # Zoom in
        elif delta < 0:
            factor = self._zoom_factor    # Zoom out

        if factor != 1.0:
            new_range = self._view_range * factor
            # Clamp range
            self._view_range = max(self._min_range, min(self._max_range, new_range))
            self._is_dragging = True
            self.update() # Trigger repaint

            # 啟動一個短定時器，在延遲後恢復文字顯示
            # 延遲時間可以調整，例如 100-250 毫秒
            self.zoom_end_timer.start(350) # 150ms 延遲

    def endZooming(self):
        """縮放操作結束後調用，用於恢復文字顯示"""
        self._is_dragging = False
        self.update() # 再次觸發繪製，此時文字會顯示

    def set_highlight_targets(self, line_numbers: set):
        """Sets the line numbers to be highlighted."""
        # 只在集合內容變化時才觸發更新
        if self._highlight_line_numbers != line_numbers:
            self._highlight_line_numbers = line_numbers.copy()
            self.update() # Trigger repaint

    def clear_highlight_targets(self):
        """Clears all highlighting."""
        if self._highlight_line_numbers: # 只在確實有高亮時才清除並更新
            self._highlight_line_numbers.clear()
            self.update() # Trigger repaint

    
# --- PreviewGLWidget ---
class PreviewGLWidget(QGLWidget):
    sound_system = None  # 開啟聲音後由 SceneEditorWindow 建立

    """用於互動式 3D 場景預覽的 OpenGL Widget"""
    glInitialized = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene_data = None
        self._camera = Camera()
        self._timer = QTimer(self)
        self._last_update_time = time.time()
        self._keys_pressed = set()
        self._mouse_locked = False
        self._camera.set_mouse_lock(self._mouse_locked)
        self._last_mouse_pos = QPoint()

        # 攝影機初始狀態
        self._camera.mouse_sensitivity = PREVIEW_MOUSE_SENSITIVITY
        self._camera.base_position = np.array([10.0, 5.0, 10.0], dtype=float)
        self._camera.yaw = -135.0
        self._camera.pitch = -20.0

        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)

        self._current_background_info = None
        self.show_ground_flag = False # Default to not showing ground in preview

    @pyqtSlot(float, float)
    def set_camera_xz_position(self, world_x, world_z):
        # print(f"PreviewGLWidget: Setting camera XZ to ({world_x:.1f}, {world_z:.1f})") # Debug
        self._camera.base_position[0] = world_x
        self._camera.base_position[2] = world_z
        self.update()
    
    def initializeGL(self):
        """OpenGL 初始化"""
        glClearColor(0.5, 0.7, 1.0, 1.0) # Default sky blue
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_TEXTURE_2D)
        glEnable(GL_LIGHTING)
        glEnable(GL_LIGHT0)
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        glLightfv(GL_LIGHT0, GL_AMBIENT, [0.3, 0.3, 0.3, 1.0])
        glLightfv(GL_LIGHT0, GL_DIFFUSE, [0.8, 0.8, 0.8, 1.0])
        glLightfv(GL_LIGHT0, GL_SPECULAR, [0.5, 0.5, 0.5, 1.0])
        glLightfv(GL_LIGHT0, GL_POSITION, [100.0, 150.0, 100.0, 1.0])
        glEnable(GL_NORMALIZE)


        ### --- START OF MODIFICATION: Initialize Cylinder Shader for Preview ---
        if hasattr(renderer, 'init_cylinder_shader'):
            print("編輯器預覽：正在初始化圓柱著色器...")
            renderer.init_cylinder_shader() # 確保在有效的GL上下文中調用
            if renderer._cylinder_shader_program_id is None:
                 print("警告 (編輯器預覽): 圓柱著色器初始化失敗！")
        else:
            print("警告 (編輯器預覽): renderer 模塊中未找到 init_cylinder_shader 函數。")
        ### --- END OF MODIFICATION ---

        if renderer._building_shader_program_id is None: # <--- 檢查 building shader
            if hasattr(renderer, 'init_building_shader'): # 假設 renderer 中有此函數
                renderer.init_building_shader()
            elif hasattr(renderer, 'init_renderer'): # 如果 building shader 在 init_renderer 中初始化
                print("PreviewGLWidget: Calling renderer.init_renderer() to ensure shaders are ready.")
                renderer.init_renderer()

        if renderer._tree_shader_program_id is None and hasattr(renderer, 'init_tree_shader'):
            renderer.init_tree_shader()
            if renderer._tree_shader_program_id is None:
                print("警告 (編輯器預覽): 樹木著色器初始化失敗！")
        if renderer._hill_shader_program_id is None and hasattr(renderer, 'init_hill_shader'):
            renderer.init_hill_shader()
            if renderer._hill_shader_program_id is None:
                print("警告 (編輯器預覽): 山丘著色器初始化失敗！")

        self._timer.timeout.connect(self.update_preview)
        self._timer.start(PREVIEW_UPDATE_INTERVAL)
        self._last_update_time = time.time()
        self.glInitialized.emit()
        print("3D Preview Widget Initialized.")

    def resizeGL(self, w, h):
        """視窗大小調整"""
        if h == 0:
            h = 1
        glViewport(0, 0, w, h)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        far_clip = renderer.GROUND_SIZE * 4 if hasattr(renderer, 'GROUND_SIZE') else 1000.0
        gluPerspective(45, float(w) / float(h), 0.1, far_clip)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()

    def paintGL(self):
        """繪製 OpenGL 場景"""
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()

#         camera_pos_for_background = self._camera.base_position
        try:
            self._camera.apply_view()
        except Exception as e:
            print(f"Error applying camera view: {e}")
            gluLookAt(10, 5, 10, 0, 0, 0, 0, 1, 0) # Fallback view

        # --- 繪製背景 (Skybox/Skydome) ---
        original_depth_mask = glGetBooleanv(GL_DEPTH_WRITEMASK) # 保存原始深度遮罩狀態
        try:
            if self._current_background_info:
                # --- >>> DEBUG <<< ---
#                 print(f"DEBUG: Calling draw_background with: {self._current_background_info}")
                # --- >>> END DEBUG <<< ---
                # draw_background 內部會處理深度測試和光照禁用
                renderer.draw_background(self._current_background_info, self._camera)
                # --- >>> DEBUG <<< ---
#                 print("DEBUG: draw_background call finished.")
                # --- >>> END DEBUG <<< ---
        except Exception as e:
            print(f"Error drawing background in preview: {e}")
        finally:
             # 確保恢復深度遮罩，即使背景繪製出錯
             # 如果 draw_background 內部禁用了深度測試而不是深度遮罩，這裡可能需要 glEnable(GL_DEPTH_TEST)
             if not original_depth_mask:
                 # print("Warning: Depth mask was already false before drawing background?") # Debug
                 pass
             # 假設 draw_background 會正確恢復它修改的狀態，或者在這裡強制恢復
             glDepthMask(GL_TRUE) # 確保主場景可以寫入深度緩衝
             glEnable(GL_DEPTH_TEST) # 確保深度測試啟用
             glEnable(GL_LIGHTING)   # 確保光照啟用 (如果 draw_background 關閉了它)


        # --- 繪製場景內容 ---
        try:
            renderer.draw_far_objects(self._scene_data, 45, self.width() / max(1, self.height()))
            renderer.draw_ground(self.show_ground_flag)
            if self._scene_data:
                if self._scene_data.track:
                    renderer.draw_track(self._scene_data.track)
                renderer.draw_scene_objects(self._scene_data)
        except Exception as e:
            print(f"Error drawing scene contents in preview: {e}")

    def update_preview(self):
        """由 QTimer 触发的更新循环，主要处理键盘移动导致的位置变化"""
        current_time = time.time()
        dt = current_time - self._last_update_time
        self._last_update_time = current_time
        dt = min(dt, 0.1) # Clamp dt

        # --- 记录位置变化 ---
        position_changed = False
        old_pos = np.copy(self._camera.base_position)

        # 处理键盘移动
        self._update_camera_position(dt)

        if self.sound_system:
            yaw = math.radians(self._camera.yaw)
            self.sound_system.update(self._camera.base_position, (math.sin(yaw), math.cos(yaw)))

        # 检查位置是否变化
        if not np.allclose(old_pos, self._camera.base_position, atol=1e-6):
            position_changed = True

        # --- 仅在位置改变时请求重绘 ---
        # 角度变化现在由 mouseMoveEvent 立即触发更新
        if position_changed:
            self.update() # Request repaint ONLY if camera moved via keyboard

    def _update_camera_position(self, dt):
        """根據按下的按鍵更新攝影機位置"""
        if not self._keys_pressed:
            return

        is_accelerating = Qt.Key_Shift in self._keys_pressed
        current_speed = PREVIEW_MOVE_SPEED * PREVIEW_ACCEL_FACTOR if is_accelerating else PREVIEW_MOVE_SPEED

        move_vector = np.array([0.0, 0.0, 0.0], dtype=float)
        yaw_rad = math.radians(self._camera.yaw)
        pitch_rad = math.radians(self._camera.pitch)
        cos_pitch = math.cos(pitch_rad)

        cam_forward = np.array([cos_pitch * math.sin(yaw_rad), math.sin(pitch_rad), cos_pitch * math.cos(yaw_rad)], dtype=float)
        norm_fwd = np.linalg.norm(cam_forward)
        if norm_fwd > 1e-6:
            cam_forward /= norm_fwd

        world_up = np.array([0.0, 1.0, 0.0], dtype=float)
        cam_right = np.cross(cam_forward, world_up)
        norm_right = np.linalg.norm(cam_right)
        if norm_right > 1e-6:
            cam_right /= norm_right
        else:
            cam_right = np.array([1.0, 0.0, 0.0], dtype=float) # Fallback if looking straight up/down

        cam_up = world_up # Movement uses world up

        if Qt.Key_W in self._keys_pressed: move_vector += cam_forward
        if Qt.Key_S in self._keys_pressed: move_vector -= cam_forward
        if Qt.Key_A in self._keys_pressed: move_vector -= cam_right
        if Qt.Key_D in self._keys_pressed: move_vector += cam_right
        if Qt.Key_Space in self._keys_pressed: move_vector += cam_up
        if Qt.Key_Q in self._keys_pressed: move_vector -= cam_up

        norm_move = np.linalg.norm(move_vector)
        if norm_move > 1e-6:
            move_vector /= norm_move
            self._camera.base_position += move_vector * current_speed * dt

    def update_scene(self, scene_object, background_info=None):
        """接收新的場景數據和對應的背景資訊。
           假定 scene_object 中的資源 (如VBOs) 已經在正確的上下文中被創建。
           此方法僅更新內部數據指針並觸發重繪。
        """
        should_trigger_repaint = False
        
        # 注意：這裡不再清理舊的 self._scene_data 中的OpenGL資源，
        # 因為這個職責已經移交給了 _perform_preview_update_logic，
        # 它會在將新的 scene_object 賦值給 PreviewGLWidget._scene_data 之前完成清理。
        
        if isinstance(scene_object, Scene) or scene_object is None:
            if self._scene_data is not scene_object or self._current_background_info != background_info:
                self._scene_data = scene_object # 直接指向新的，已處理好資源的場景對象
                self._current_background_info = background_info
                should_trigger_repaint = True
        else:
            print("Editor Preview received invalid scene data type.")

        if should_trigger_repaint:
            self.update()

    def keyPressEvent(self, event):
        key = event.key()
        self._keys_pressed.add(key)
        should_update = False # Flag to check if we need an immediate update

        if key == Qt.Key_Tab:
            self.toggle_mouse_lock()
            should_update = True # Update to show/hide cursor immediately
        elif key == Qt.Key_G:
            self.show_ground_flag = not self.show_ground_flag
            should_update = True # Update to show/hide ground immediately
            print(f"3D Preview Ground: {'ON' if self.show_ground_flag else 'OFF'}") # Feedback
        elif key == Qt.Key_Escape:
            if self._mouse_locked:
                self._release_mouse()
                should_update = True # Update to show cursor immediately

        # 如果是移动键，不需要立即更新，让 timer loop 在下一帧检测变化
        # if key in [Qt.Key_W, Qt.Key_S, Qt.Key_A, Qt.Key_D, Qt.Key_Space, Qt.Key_Q]:
        #    pass # Let the timer handle updates for movement

        if should_update:
            self.update() # Trigger immediate repaint if needed

        event.accept()
        
    def keyReleaseEvent(self, event):
        if not event.isAutoRepeat():
            self._keys_pressed.discard(event.key())
        event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self._mouse_locked:
            self.toggle_mouse_lock()
            # toggle_mouse_lock 内部会调用 update()
        event.accept()

    def mouseMoveEvent(self, event):
        if self._mouse_locked:
            current_pos = event.pos()
            delta = current_pos - self._last_mouse_pos

            # --- 记录更新前的角度 ---
            old_yaw = self._camera.yaw
            old_pitch = self._camera.pitch

            # --- 更新相机角度 ---
            self._camera.update_angles(delta.x(), delta.y())

            # --- 检查角度是否真的改变了 ---
            # 这可以防止因微小的、未改变角度的 delta (可能由光标居中引起) 触发不必要的更新
            angles_changed = (old_yaw != self._camera.yaw or old_pitch != self._camera.pitch)

            # --- 居中光标 (保持不变) ---
            center_pos = QPoint(self.width() // 2, self.height() // 2)
            # 仅当光标实际移出中心且角度已改变时才重置光标位置
            if current_pos != center_pos and angles_changed:
                QCursor.setPos(self.mapToGlobal(center_pos))
                self._last_mouse_pos = center_pos
            else:
                 # 否则，只更新最后的位置，不重置光标（避免在中心点时的抖动）
                self._last_mouse_pos = current_pos


            # --- 如果角度改变了，立即触发重绘 ---
            if angles_changed:
                self.update() # <--- !! 添加这一行 !!

        else:
            # 鼠标未锁定时，仍然更新 last_mouse_pos，但不触发更新
            self._last_mouse_pos = event.pos()

        event.accept()
        
    def focusOutEvent(self, event):
        if self._mouse_locked:
            self._release_mouse()
        self._keys_pressed.clear() # Clear keys when losing focus
        event.accept()

    def _grab_mouse(self):
        if not self._mouse_locked:
            self.grabMouse()
            self.setCursor(Qt.BlankCursor)
            self._mouse_locked = True
            self._camera.set_mouse_lock(True)
            center_pos = QPoint(self.width() // 2, self.height() // 2)
            self._last_mouse_pos = center_pos
            QCursor.setPos(self.mapToGlobal(center_pos)) # Move cursor to center
            self.update() # Update to reflect cursor change

    def _release_mouse(self):
        if self._mouse_locked:
            self.releaseMouse()
            self.setCursor(Qt.ArrowCursor)
            self._mouse_locked = False
            self._camera.set_mouse_lock(False)
            self.update() # Update to reflect cursor change

    def toggle_mouse_lock(self):
        # 这个函数本身调用 _grab_mouse 或 _release_mouse，
        # 而这两个函数内部已经调用了 self.update()，所以这里不需要再调用
        if self._mouse_locked:
            self._release_mouse()
        else:
            self._grab_mouse()

# --- SceneTableWidget ---
class SceneTableWidget(QTableWidget):
    sceneDataChanged = pyqtSignal()
    f7TuningModeChanged = pyqtSignal(int) # <--- 新增信號，參數為行號 (0-based) 或 -1
    textureRelatedChangeOccurred = pyqtSignal()
    HEADER_PADDING = 20
    MIN_COLUMN_WIDTH = 40

    def __init__(self, parent=None):
        super().__init__(parent)
        self.embedded_settings_str = None # 場景檔內嵌的視角設定,存檔時原樣寫回
        self._data_modified = False
        self._filepath = None 
        self._command_hints = scene_parser.COMMAND_HINTS
        
        # --- 選擇模式和行為設置 (修正版) ---
        # 1. 設置選擇模式 (Selection Mode):
        #    QAbstractItemView.SingleSelection: 一次只能選一個項目 (單元格或行，取決於Behavior)
        #    QAbstractItemView.ContiguousSelection: 可以選擇一個連續的塊
        #    QAbstractItemView.ExtendedSelection: 可以用 Ctrl/Shift 選擇多個不連續或連續的項目
        #    為了支持 Shift+點擊行號選擇多行，我們需要 ExtendedSelection。
        self.setSelectionMode(QAbstractItemView.ExtendedSelection) 
        
        # 2. 設置選擇行為 (Selection Behavior):
        #    QAbstractItemView.SelectItems: 點擊一個單元格，選中的是該單元格。
        #    QAbstractItemView.SelectRows: 點擊一個單元格，選中的是該單元格所在的整行。
        #    QAbstractItemView.SelectColumns: 點擊一個單元格，選中的是該單元格所在的整列。
        # 我們的目標是：點擊單元格選中單元格，點擊行號選中行。
        # 所以，主要的選擇行為應該是 SelectItems。
        self.setSelectionBehavior(QAbstractItemView.SelectItems)
        # ------------------------------------
        
        self.verticalHeader().setVisible(True)
        # --- 允許點擊行號來選中整行 ---
        self.verticalHeader().setSectionsClickable(True) 
        # 當行號被點擊時，我們連接到一個槽函數來處理行選擇
        self.verticalHeader().sectionClicked.connect(self.select_row_on_header_click)
        # -----------------------------

        self.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        # self.horizontalHeader().setSectionsClickable(False) # 通常不需要點擊列頭來選中整列

        self.currentCellChanged.connect(self._on_current_cell_changed)
        self.itemChanged.connect(self._on_item_changed)
        self.needUpdate = False  # <--- 添加這一行
        self._last_active_row = -1

        self._is_coord_tuning_mode = False # <--- 新增狀態變數
        self._tuning_target_row = -1      # <--- 記錄進入微調模式時的目標行

        self.header_update_timer = QTimer(self)
        self.header_update_timer.setSingleShot(True)
        self.header_update_timer.timeout.connect(self._perform_header_update)
        self._pending_header_update_row = -1

    @pyqtSlot(int) # 導入 pyqtSlot
    def select_row_on_header_click(self, logicalIndex):
        """當垂直表頭（行號）被點擊時，選中對應的整行。"""
        # print(f"DEBUG: Vertical header clicked for row {logicalIndex}")
        self.clearSelection() # 清除之前的選擇（如果有的話）
        self.selectRow(logicalIndex) # 選中被點擊的整行
        
    def _resize_columns_to_header_labels(self):
        header = self.horizontalHeader()
        header_font = header.font()
        if not header_font:
            return
        fm = QFontMetrics(header_font)
        for col in range(self.columnCount()):
            # Give command column a reasonable width
            if col == 0:
                # Use width of a longer command like 'building' for estimate
                width = fm.horizontalAdvance("building") + self.HEADER_PADDING
                self.setColumnWidth(col, max(self.MIN_COLUMN_WIDTH * 2, width)) # Ensure min width
                continue
            # Resize other columns based on header text
            header_item = self.horizontalHeaderItem(col)
            header_text = header_item.text() if header_item else f"P{col}"
            text_width = fm.horizontalAdvance(header_text)
            final_width = max(self.MIN_COLUMN_WIDTH, text_width + self.HEADER_PADDING)
            self.setColumnWidth(col, final_width)

    def load_scene_file(self, filepath_to_load: str) -> tuple[bool, str | None]: # 更新返回類型提示
        remember_row = self._last_active_row 
        self.clear()
        self.setRowCount(0)
        self.setColumnCount(0)
        self._filepath = None # Reset filepath initially
        self.embedded_settings_str = None

        extracted_settings_str_for_editor = None # 用於存儲提取的設定字串

        if not filepath_to_load or not os.path.exists(filepath_to_load): # Check if path is valid
            # If no path or path doesn't exist, set to empty state
            self.insertRow(0)
            self.setColumnCount(1)
            self.setHorizontalHeaderLabels(["Command"])
            self._resize_columns_to_header_labels()
            self._data_modified = False # No data loaded, so not modified from this "empty" state
            return False, None # 返回載入失敗和 None 設定字串

        try:
            with open(filepath_to_load, 'r', encoding='utf-8') as f:
                raw_lines_from_file = f.readlines()

            self._filepath = filepath_to_load # <--- 更新：成功打開檔案後設定路徑

            # >>> 新增：過濾掉設定行，只用有效指令行填充表格 <<<
            EDITOR_SETTINGS_PREFIX_FOR_LOAD = "#EDITOR_SCENE_SETTINGS_JSON:"
            lines_for_table = []
            for line_content in raw_lines_from_file:
                stripped_line = line_content.strip()
                if stripped_line.startswith(EDITOR_SETTINGS_PREFIX_FOR_LOAD):
                    # 提取設定字串供 SceneEditorWindow 使用
                    try:
                        # 假設 JSON 字串在冒號和可選的空格之後
                        json_data_part = stripped_line[len(EDITOR_SETTINGS_PREFIX_FOR_LOAD):].lstrip()
                        # 驗證一下是否真的像 JSON (簡單檢查花括號)
                        if json_data_part.startswith("{") and json_data_part.endswith("}"):
                            extracted_settings_str_for_editor = json_data_part
                            self.embedded_settings_str = json_data_part
                            print(f"資訊 (表格): 從 '{os.path.basename(filepath_to_load)}' 提取到內嵌編輯器設定。")
                        else:
                            print(f"警告 (表格): 找到設定標記但內容不像JSON: {stripped_line}")
                    except Exception as e_extract_tbl:
                        print(f"警告 (表格): 提取內嵌設定時出錯: {e_extract_tbl}")
                    # 不論提取成功與否，這一行都不加入 lines_for_table
                else:
                    lines_for_table.append(line_content) 
            # >>> 結束新增過濾 <<<

            if not lines_for_table: 
                self.insertRow(0)
                self.setColumnCount(1)
                self.setHorizontalHeaderLabels(["Command"])
                self._resize_columns_to_header_labels()
                self._data_modified = False # Empty file, not modified from this state
                # self.sceneDataChanged.emit() # Emit even for empty, so previews clear
                return True, extracted_settings_str_for_editor

            max_cols = 0
            for line_content in lines_for_table:
                stripped_line = line_content.strip()
                # if stripped_line and not stripped_line.startswith('#'): <--- 這個判斷可能過於嚴格，普通註解也應載入表格
                if stripped_line: # 只要不是空行就處理
                    # 如果行以 '#' 開頭，但不是編輯器設定標記，則它是普通註解，應載入
                    if stripped_line.startswith('#') and stripped_line.startswith(EDITOR_SETTINGS_PREFIX_FOR_LOAD):
                        continue # 再次確認跳過（理論上已被上面的邏輯處理）
                    max_cols = max(max_cols, len(stripped_line.split()))
            max_cols = max(1, max_cols)

            self.setColumnCount(max_cols + 8) # Add some buffer columns
            self.setRowCount(len(lines_for_table))

            self.blockSignals(True) 
            try:
                for row, line_content in enumerate(lines_for_table):
                    self.setVerticalHeaderItem(row, QTableWidgetItem(str(row + 1)))
                    parts = line_content.strip().split()
                    if not parts and self.columnCount() > 0:
                        self.setItem(row, 0, QTableWidgetItem(line_content.strip())) # 保留空行或純註解行的原始内容（如果需要）
                                                                                    # 或者對於空指令行只設空 item: self.setItem(row, 0, QTableWidgetItem(""))
                    else:
                        for col, part in enumerate(parts):
                            item = QTableWidgetItem(part)
                            self.setItem(row, col, item)
                    for col in range(len(parts), self.columnCount()):
                        self.setItem(row, col, QTableWidgetItem(""))
            finally:
                self.blockSignals(False)

            self._data_modified = False
            if self.rowCount() > 0:
                self._on_current_cell_changed(0, 0, -1, -1) 
            else: 
                self.setHorizontalHeaderLabels(["Command"] + [f"P{i+1}" for i in range(max_cols-1 if max_cols > 0 else 0)])
                self._resize_columns_to_header_labels()
            # self.sceneDataChanged.emit() # Moved to SceneEditorWindow after this returns

            new_row_count = self.rowCount()
            if 0 <= remember_row < new_row_count:
                item_to_scroll = self.item(remember_row, 0) 
                if item_to_scroll:
                    self.setCurrentCell(remember_row, 0)
                    self.scrollToItem(item_to_scroll, QAbstractItemView.PositionAtCenter)
                    self._last_active_row = remember_row 
            else:
                self._last_active_row = -1 
            return True, extracted_settings_str_for_editor # 返回成功和提取的設定

        except Exception as e:
            print(f"Error loading scene file '{filepath_to_load}': {e}")
            self.clear()
            self.setRowCount(0)
            self.setColumnCount(0)
            self._filepath = None # <--- 更新：載入失敗，路徑無效
            self._last_active_row = -1 
            return False, None

    def get_current_filepath(self):
        """Returns the path of the currently loaded file."""
        return self._filepath

    def set_current_filepath(self, filepath):
        """Sets the internal filepath. Called by the main window after save as."""
        self._filepath = filepath
        
    def get_scene_lines(self):
        lines = []
        # 設定一個合理的單行最大參數檢查數量，以防表格列數異常大但實際無數據
        # 這個值應該大於你所有指令中可能有的最大參數個數
        MAX_PARAMS_PER_LINE_CHECK = 30 # 例如， building 指令有約17個參數

        for r in range(self.rowCount()):
            row_parts = []
            # 從第一列開始，逐列檢查是否有內容
            # 我們遍歷到 MAX_PARAMS_PER_LINE_CHECK 或者 self.columnCount() 中較小者，
            # 再額外檢查幾列以捕獲超出 columnCount 但用戶已輸入的內容。
            # 一個更簡單的方法是，直接迭代到 MAX_PARAMS_PER_LINE_CHECK，然後清理。
            
            # 實際有效的列數，我們應該考慮表格本身的 columnCount
            # 但也允許探測超出 columnCount 的、用戶可能剛輸入的單元格
            # 我們可以迭代到 max(self.columnCount(), REASONABLE_USER_INPUT_LIMIT)
            # 或者簡單地迭代到一個較大的固定數，然後清理尾部空值。

            potential_max_cols = max(self.columnCount(), MAX_PARAMS_PER_LINE_CHECK) # 看哪個更大
            # 但如果 columnCount 本身就很大了，就不需要 MAX_PARAMS_PER_LINE_CHECK
            # 應該是：檢查到 self.columnCount()，然後再往後探測幾列
            # 或者，直接用一個足夠大的數，然後清理。

            for c in range(potential_max_cols): # 高度網格每行可達數百欄,不能只取前 30 欄
                item = self.item(r, c) # self.item(r,c) 在 c >= columnCount() 時會返回 None
                
                if item and item.text().strip(): # 有 item 且文本不為空
                    row_parts.append(item.text().strip())
                elif c < self.columnCount(): 
                    # 在 columnCount 範圍內，即使是空 item 或空文本，也先用空字符串佔位
                    # 以保持參數順序，後續會清理尾部空字符串
                    row_parts.append("") 
                else:
                    # 超出了 columnCount，並且 item 為 None 或文本為空，說明後面沒有數據了
                    break 
            
            # 清理尾部的空字符串 (這些是因為 columnCount 範圍內但單元格為空而添加的)
            while row_parts and row_parts[-1] == "":
                row_parts.pop()

            if row_parts: # 只有當行真的有內容（或至少有一個非空字串的參數）時才添加
                lines.append(" ".join(row_parts))
            else:
                # 如果想保留表格中的視覺空行作為場景文件中的空行
                lines.append("")
        
        # 在函數末尾打印，用於調試
        # print(f"DEBUG: get_scene_lines() returning: {lines}")
        return lines

    def is_modified(self):
        return self._data_modified

    def mark_saved(self):
        self._data_modified = False

    def is_row_empty(self, row_index):
        if not (0 <= row_index < self.rowCount()):
            return False
        for col in range(self.columnCount()):
            item = self.item(row_index, col)
            if item is not None and item.text().strip():
                return False # Found non-empty cell
        return True # All cells are empty or whitespace

    # --- 新增：重新編號垂直表頭 ---
    def renumber_vertical_headers(self):
        """Updates the vertical header numbers after row insertion/deletion."""
        for r in range(self.rowCount()):
            self.setVerticalHeaderItem(r, QTableWidgetItem(str(r + 1)))
    # -----------------------------

    # --- 新增：複製選中行 ---
    def copy_selected_rows(self):
        """Copies the content of selected rows to the clipboard."""
        selected_indexes = self.selectionModel().selectedRows()
        if not selected_indexes:
            return

        # Sort selected rows by index
        rows_to_copy = sorted([index.row() for index in selected_indexes])

        clipboard_text = ""
        for row in rows_to_copy:
            row_data = []
            # --- MODIFICATION: Iterate only up to actual content for copying ---
            has_content = False
            temp_row_parts = []
            for col in range(self.columnCount()):
                item = self.item(row, col)
                cell_text = item.text() if item else ""
                temp_row_parts.append(cell_text)
                if cell_text: has_content = True
            # Trim trailing empty cells from the copied line, but only if there was content
            if has_content:
                while temp_row_parts and not temp_row_parts[-1]:
                    temp_row_parts.pop()
            row_data = temp_row_parts
            # --- END OF MODIFICATION ---
            clipboard_text += "\t".join(row_data) + "\n"

        if clipboard_text:
            clipboard = QApplication.clipboard()
            clipboard.setText(clipboard_text)
            # print(f"Copied {len(rows_to_copy)} rows to clipboard.") # Debug
    # ------------------------

    # --- 新增：貼上行 (插入模式) ---
    def paste_rows(self):
        """Pastes rows from the clipboard, inserting them below the current selection."""
        clipboard = QApplication.clipboard()
        clipboard_text = clipboard.text()
        if not clipboard_text:
            return

        # Determine insertion point
        current_row = self.currentRow() # Gets the row of the cell with focus
        selected_indexes = self.selectionModel().selectedRows()

        insert_row_index = -1
        if selected_indexes:
             # Insert below the last selected row
             insert_row_index = max(index.row() for index in selected_indexes) + 1
        elif current_row >= 0:
             # Insert below the current row if no full rows are selected
             insert_row_index = current_row + 1
        else:
             # Insert at the end if nothing is selected
             insert_row_index = self.rowCount()

        # Parse clipboard text into rows and columns
        lines = clipboard_text.strip('\n').split('\n')
        pasted_data = [line.split('\t') for line in lines]
        if not pasted_data: return

        self.blockSignals(True) 
        try:
            # --- MODIFICATION: Ensure table has enough columns for pasted data ---
            max_pasted_cols = 0
            for row_parts in pasted_data:
                max_pasted_cols = max(max_pasted_cols, len(row_parts))
            
            current_col_count = self.columnCount()
            if max_pasted_cols > current_col_count:
                self.setColumnCount(max_pasted_cols)
                # Update headers for new columns if necessary (though _on_current_cell_changed will do it)
                # for c_idx in range(current_col_count, max_pasted_cols):
                #     self.setHorizontalHeaderItem(c_idx, QTableWidgetItem(f"P{c_idx}"))
            col_count_to_use = self.columnCount() # Use updated column count
            # --- END OF MODIFICATION ---

            num_pasted = 0
            for i, row_parts in enumerate(pasted_data):
                actual_insert_pos = insert_row_index + i
                self.insertRow(actual_insert_pos)
                for col, part in enumerate(row_parts):
                    if col < col_count_to_use: 
                        item = QTableWidgetItem(part)
                        # --- 確保貼上的 Item 也是可編輯的 ---
                        # 假設原始的可編輯性是期望的，如果需要強制，則取消註解
                        # flags = item.flags() | Qt.ItemIsEditable
                        # item.setFlags(flags)
                        # ---------------------------------
                        self.setItem(actual_insert_pos, col, item)
                for col in range(len(row_parts), col_count_to_use):
                     item = QTableWidgetItem("")
                     # flags = item.flags() | Qt.ItemIsEditable
                     # item.setFlags(flags)
                     self.setItem(actual_insert_pos, col, item)
                num_pasted += 1
        finally:
            self.blockSignals(False)

        if num_pasted > 0:
            self.renumber_vertical_headers() # Update row numbers
            self._data_modified = True
            self.sceneDataChanged.emit() # Trigger preview update after paste
            # print(f"Pasted {num_pasted} rows at index {insert_row_index}.") # Debug
            # Optionally, select the newly pasted rows
            self.clearSelection()
            selection_range = QtWidgets.QTableWidgetSelectionRange(insert_row_index, 0, insert_row_index + num_pasted - 1, self.columnCount() - 1)
            self.setRangeSelected(selection_range, True)
            item_to_scroll = self.item(insert_row_index, 0)
            if item_to_scroll:
                self.scrollToItem(item_to_scroll, QAbstractItemView.PositionAtCenter)
    # --------------------------

    # --- OSM 自動生成輔助：插入純文字行 / 清除 auto-osm 區塊 ---
    def get_row_text(self, row):
        """把某一行的所有非空儲存格以空格重組成一行文字。"""
        parts = []
        for c in range(self.columnCount()):
            item = self.item(row, c)
            if item and item.text().strip():
                parts.append(item.text().strip())
        return " ".join(parts)

    def insert_text_lines(self, text_lines, at_index=0):
        """在 at_index 處插入多行純文字（每行依空白拆成儲存格）。"""
        if not text_lines:
            return 0
        max_cols = max(len(line.split()) for line in text_lines)
        if max_cols > self.columnCount():
            self.setColumnCount(max_cols)
        self.blockSignals(True)
        try:
            for i, line in enumerate(text_lines):
                row = at_index + i
                self.insertRow(row)
                parts = line.split()
                for col, part in enumerate(parts):
                    self.setItem(row, col, QTableWidgetItem(part))
                for col in range(len(parts), self.columnCount()):
                    self.setItem(row, col, QTableWidgetItem(""))
        finally:
            self.blockSignals(False)
        self.renumber_vertical_headers()
        self._data_modified = True
        self.sceneDataChanged.emit()
        return len(text_lines)

    def remove_auto_osm_rows(self):
        """移除所有 '# auto-osm begin' 到 '# auto-osm end' 的區塊，回傳移除的行數。"""
        ranges = []
        start = None
        for r in range(self.rowCount()):
            text = self.get_row_text(r)
            if start is None and text.startswith("# auto-osm begin"):
                start = r
            elif start is not None and text.startswith("# auto-osm end"):
                ranges.append((start, r))
                start = None
        if start is not None:  # begin 沒有對應 end，整段刪到區塊起點為止只刪 begin 行
            ranges.append((start, start))
        removed = 0
        self.blockSignals(True)
        try:
            for s, e in reversed(ranges):
                for r in range(e, s - 1, -1):
                    self.removeRow(r)
                    removed += 1
        finally:
            self.blockSignals(False)
        if removed:
            self.renumber_vertical_headers()
            self._data_modified = True
            self.sceneDataChanged.emit()
        return removed

    def _is_any_full_row_selected(self):
        """檢查是否有至少一個完整的行被選中。"""
        selected_ranges = self.selectedRanges()
        if not selected_ranges:
            return False
        for r_range in selected_ranges:
            # 如果一個選擇範圍覆蓋了從第一列到最後一列，我們認為它是一個完整的行選擇的一部分
            if r_range.leftColumn() == 0 and r_range.rightColumn() == self.columnCount() - 1:
                return True
        return False

    def _get_selected_full_rows_indices(self):
        """獲取所有被完整選中的行的索引列表，按升序排列。"""
        selected_rows = set()
        selected_ranges = self.selectedRanges()
        if not selected_ranges:
            return []
        for r_range in selected_ranges:
            if r_range.leftColumn() == 0 and r_range.rightColumn() == self.columnCount() - 1:
                for i in range(r_range.topRow(), r_range.bottomRow() + 1):
                    selected_rows.add(i)
        return sorted(list(selected_rows))

    def get_param_column_indices(self, command_str):
        """ 根據指令字符串，從COMMAND_HINTS返回x,y,z參數的列索引(相對於參數列表) """
        indices = {"x": -1, "y": -1, "z": -1}
        if not command_str or command_str not in self._command_hints:
            return indices
        
        hints = self._command_hints[command_str] # ["cmd", "param1", "param2", ...]
        
        # 查找X相關參數 (通常是第一個位置參數)
        # 我們需要更智能地匹配 "x", "rel_x", "cx" 等
        # 簡單起見，我們先假設位置參數總是在 hints[1], hints[2], hints[3]
        # 並且它們分別對應 X, Y, Z (這是一個強假設，可能需要改進)
        
        # 尋找與 'x', 'rel_x', 'cx' 相關的 (通常是第一個座標參數)
        for i, hint in enumerate(hints):
            if i == 0: continue # 跳過 "cmd"
            hint_lower = hint.lower()
            if "x" in hint_lower and indices["x"] == -1 and "height" not in hint_lower and "width" not in hint_lower and "ridge" not in hint_lower and "eave" not in hint_lower: # 排除尺寸等
                indices["x"] = i # 記錄的是在 hints 列表中的索引
                continue
            if "y" in hint_lower and indices["y"] == -1 and "ry" not in hint_lower and "height" not in hint_lower and "ridge" not in hint_lower and "eave" not in hint_lower:
                indices["y"] = i
                continue
            if "z" in hint_lower and indices["z"] == -1 and "rz" not in hint_lower and "length" not in hint_lower and "ridge" not in hint_lower and "eave" not in hint_lower:
                indices["z"] = i
                continue
        
        # COMMAND_HINTS 中的索引是從0開始的，第一個是 "cmd"
        # 所以實際的表格列索引是 hints 列表中的索引 (因為 parts[0] 是指令)
        if indices["x"] != -1: indices["x_col"] = indices["x"] # 表格列索引
        if indices["y"] != -1: indices["y_col"] = indices["y"]
        if indices["z"] != -1: indices["z_col"] = indices["z"]

        # print(f"DEBUG: Param indices for '{command_str}': {indices}")
        return indices

    def modify_cell_value(self, row, col_index, delta):
        """ 讀取單元格，增加delta，寫回，並觸發更新 """
        if col_index == -1 or col_index >= self.columnCount(): # 檢查列索引是否有效
            return False 
            
        item = self.item(row, col_index)
        if not item: # 如果單元格不存在，嘗試創建一個
            item = QTableWidgetItem("")
            self.setItem(row, col_index, item)
            # print(f"DEBUG: Created new item for cell ({row}, {col_index})")

        current_text = item.text()
        try:
            current_value = float(current_text) if current_text else 0.0
            new_value = round(current_value + delta, 2) # 四捨五入到兩位小數
            current_focused_row = self.currentRow() # 應該等於傳入的 row
            current_focused_col = self.currentColumn() # 應該是指令列 (0)

            
            item.setText(str(new_value))
            self._on_item_changed(item) # 觸發更新, 這個會設置 self.needUpdate = True
            self._on_current_cell_changed(row, current_focused_col, 
                                          row, current_focused_col, # previousRow/Col 設為與当前相同
                                          force_update_regardless_of_row_change=True)
            # print(f"DEBUG: Modified cell ({row}, {col_index}) from '{current_text}' to '{new_value}'")
            return True
        except ValueError:
            print(f"警告: 單元格 ({row}, {col_index}) 的內容 '{current_text}' 不是有效數字。")
            return False

    def enter_coord_tuning_mode(self):
        """進入座標微調模式"""
        if self.currentRow() >= 0:
            self._is_coord_tuning_mode = True
            self._tuning_target_row = self.currentRow() # 記錄當前行作為微調目標
            # 可以更新狀態欄或給出視覺提示
            main_window = self.window()                    
            if hasattr(main_window, 'statusBar'):
                main_window.statusBar.showMessage(f"座標微調模式已激活 (行: {self._tuning_target_row + 1}). 按方向鍵/PgUpDn調整，ESC退出。", 0) # 持續顯示
            print(f"DEBUG: Entered coord tuning mode for row {self._tuning_target_row}")
            # 可以考慮改變表格的選中樣式或光標，但暫時先不加複雜度
            self.f7TuningModeChanged.emit(self._tuning_target_row) # <--- 發射信號，傳遞0-based行索引

    def exit_coord_tuning_mode(self):
        """退出座標微調模式"""
        if self._is_coord_tuning_mode:
            self._is_coord_tuning_mode = False
            self._tuning_target_row = -1
            main_window = self.window()                    
            if hasattr(main_window, 'statusBar'):
                main_window.statusBar.clearMessage()
                main_window.statusBar.showMessage("已退出座標微調模式。", 2000)
            print("DEBUG: Exited coord tuning mode.")
            self.f7TuningModeChanged.emit(-1) # <--- 發射信號，-1 表示退出模式

    def _can_row_be_tuned(self, row_index):
        """
        檢查給定的行是否包含一個有效的、可進行座標微調的指令。
        """
        if not (0 <= row_index < self.rowCount()):
            return False

        # 1. 檢查指令儲存格是否有內容
        command_item = self.item(row_index, 0)
        if not command_item or not command_item.text().strip():
            # print(f"DEBUG: Row {row_index} cannot be tuned: No command text.") # Debug
            return False
        command_str = command_item.text().lower().strip()

        # 2. 檢查指令是否在 COMMAND_HINTS 中
        if command_str not in self._command_hints:
            # print(f"DEBUG: Row {row_index} cannot be tuned: Command '{command_str}' not in hints.") # Debug
            return False

        # 3. 檢查指令是否有可微調的座標參數
        #    我們使用 get_param_column_indices 來判斷，如果它能返回至少一個有效的座標列索引即可。
        param_indices = self.get_param_column_indices(command_str)
        # 只要 "x_col", "y_col", 或 "z_col" 中至少有一個存在且有效 (即不是 -1)，就認為可以微調
        can_tune_x = "x_col" in param_indices and param_indices["x_col"] != -1
        can_tune_y = "y_col" in param_indices and param_indices["y_col"] != -1
        can_tune_z = "z_col" in param_indices and param_indices["z_col"] != -1

        if not (can_tune_x or can_tune_y or can_tune_z):
            # print(f"DEBUG: Row {row_index} (cmd: '{command_str}') cannot be tuned: No x, y, or z parameters found for tuning.") # Debug
            return False

        # print(f"DEBUG: Row {row_index} (cmd: '{command_str}') CAN be tuned.") # Debug
        return True


    def keyPressEvent(self, event):
        key = event.key()
        modifiers = event.modifiers()

        current_row = self.currentRow()   # 當前有焦點的行
        current_col = self.currentColumn() # 當前有焦點的列

        # --- 處理模式切換 ---
        if key == Qt.Key_F7: # <--- 假設使用 F7 進入微調模式
            if not self._is_coord_tuning_mode:
                # >>> 修改：增加有效性檢查 <<<
                if current_row >= 0 and self._can_row_be_tuned(current_row): # 檢查是否可微調
                    self.enter_coord_tuning_mode()
                    event.accept()
                    return
                else:
                    # 如果不可微調，可以給使用者一個提示
                    main_window = self.window()
                    if hasattr(main_window, 'statusBar'):
                        status_message = f"行 {current_row + 1}：沒有可微調的座標參數。"
                        if current_row < 0:
                            status_message = "請先選擇一個包含有效指令的行來進行座標微調。"
                        elif not (self.item(current_row, 0) and self.item(current_row, 0).text().strip()):
                            status_message = f"行 {current_row + 1}：指令為空，無法進行座標微調。"
                        main_window.statusBar.showMessage(status_message, 3000)
                    print(f"DEBUG: F7 pressed on row {current_row}, but it's not tunable or no valid row selected.") # Debug
                    event.accept() # 仍然接受事件，防止進一步傳播
                    return
                # >>> 結束修改 <<<            
            # 如果已經在微調模式，再按F7可以選擇退出，或者什麼都不做
            else:
                self.exit_coord_tuning_mode()
                event.accept()
                return
        
        if self._is_coord_tuning_mode and key == Qt.Key_Escape: # ESC 退出微調模式
            self.exit_coord_tuning_mode()
            event.accept()
            return
        # --------------------

        # --- 新增：處理座標微調 ---
        if self._is_coord_tuning_mode and self._tuning_target_row >= 0:
            target_row_for_tuning = self._tuning_target_row
            command_item = self.item(current_row, 0)
            command_str = command_item.text().lower().strip() if command_item and command_item.text() else ""

            if command_str: # 確保有指令
                param_indices = self.get_param_column_indices(command_str)
                delta = 0.1
                if modifiers & Qt.ShiftModifier: # & 用於位元檢查
                    delta = 1.0
                
                modified = False
                if key == Qt.Key_Left:
                    if "x_col" in param_indices and param_indices["x_col"] != -1:
                        modified = self.modify_cell_value(current_row, param_indices["x_col"], -delta)
                elif key == Qt.Key_Right:
                    if "x_col" in param_indices and param_indices["x_col"] != -1:
                        modified = self.modify_cell_value(current_row, param_indices["x_col"], delta)
                elif key == Qt.Key_Up: # 上方向鍵調整 Z 負向
                    if "z_col" in param_indices and param_indices["z_col"] != -1:
                        modified = self.modify_cell_value(current_row, param_indices["z_col"], -delta)
                elif key == Qt.Key_Down: # 下方向鍵調整 Z 正向
                    if "z_col" in param_indices and param_indices["z_col"] != -1:
                        modified = self.modify_cell_value(current_row, param_indices["z_col"], delta)
                elif key == Qt.Key_PageUp:
                    if "y_col" in param_indices and param_indices["y_col"] != -1:
                        modified = self.modify_cell_value(current_row, param_indices["y_col"], delta) # Y 正向
                elif key == Qt.Key_PageDown:
                    if "y_col" in param_indices and param_indices["y_col"] != -1:
                        modified = self.modify_cell_value(current_row, param_indices["y_col"], -delta) # Y 負向
                
                if modified:
                    event.accept()
                    return # 座標微調事件已處理
            # 在微調模式下，如果按的不是有效的微調鍵，我們可能希望阻止事件的進一步傳播
            # 以免觸發其他如 Enter 編輯單元格等行為。但方向鍵本身可能會導致焦點移動。
            # 這裡需要小心處理，確保微調模式下的按鍵行為是受控的。
            # 一個簡單的方法是，如果按鍵是微調鍵之一，就 accept()。
            if key in [Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_PageUp, Qt.Key_PageDown]:
                event.accept()
                return

        # --- 結束座標微調處理 ---

        is_a_full_row_selected = self._is_any_full_row_selected()
        current_item = self.currentItem() # 當前有焦點的 item

        # --- 修改：處理複製、貼上、刪除 ---
        if event.matches(QKeySequence.Copy):
            if is_a_full_row_selected:
                self.copy_selected_rows() # copy_selected_rows 應該基於 selectedRanges()
            elif current_item: # 複製單元格內容
                clipboard = QApplication.clipboard()
                clipboard.setText(current_item.text())
            event.accept()
            return
        elif event.matches(QKeySequence.Paste):
            if is_a_full_row_selected or current_row >= 0: # 允許在某行下貼上整行數據
                self.paste_rows() # paste_rows 應該處理插入邏輯
            elif current_item and current_item.flags() & Qt.ItemIsEditable: # 貼到單元格
                clipboard = QApplication.clipboard()
                # 簡單的文本貼上，如果剪貼簿有多行，只取第一行第一個tab前的内容
                paste_text = clipboard.text()
                if paste_text:
                    # 獲取第一行（如果有多行）
                    first_line = paste_text.splitlines()[0] if '\n' in paste_text else paste_text
                    # 獲取第一個tab前的內容（如果有多列）
                    cell_text_to_paste = first_line.split('\t')[0] if '\t' in first_line else first_line
                    current_item.setText(cell_text_to_paste)
                    self._on_item_changed(current_item) # 手動觸發更改
            event.accept()
            return
        elif key in (Qt.Key_Return, Qt.Key_Enter) and modifiers == Qt.ControlModifier : # 處理 Ctrl+Enter
            if current_row >= 0: # 確保有一個有效的當前行
                self.insertRow(current_row + 1)
                self.renumber_vertical_headers()
                self.setCurrentCell(current_row + 1, 0) # 將焦點移動到新行的第一個單元格
                self._data_modified = True # 標記數據已修改
                self.sceneDataChanged.emit() # 通知預覽更新
                event.accept()
                return # Ctrl+Enter 已處理            
        elif key in (Qt.Key_Return, Qt.Key_Enter) and not modifiers: # Enter/Return without modifiers
            if self.state() == QAbstractItemView.EditingState: # 如果正在編輯單元格
                # 交給基類處理，它會完成編輯並可能移動到下一個單元格
                super().keyPressEvent(event) 
                # 通常 Qt 會自動處理好 Enter 鍵在編輯時的行為 (關閉編輯器，提交數據)
                # 如果需要，可以在這裡手動 closePersistentEditor 並 selectNextInRow
                # self.closePersistentEditor(current_item)
                # self.setCurrentCell(current_row, current_col + 1) # 簡單移動到右邊，需處理邊界
                return

            # 如果不是在編輯狀態，並且有整行被選中
            elif is_a_full_row_selected and current_row >= 0:
                # 在選中的最後一行的下方插入新行
                selected_row_indices = self._get_selected_full_rows_indices()
                insert_after_row = selected_row_indices[-1] if selected_row_indices else current_row

                self.insertRow(insert_after_row + 1)
                self.renumber_vertical_headers()
                self.setCurrentCell(insert_after_row + 1, 0)
                self._data_modified = True
                self.sceneDataChanged.emit()
                event.accept()
                return
            elif current_row >= 0 : # 沒有整行選中，但在某個單元格上按 Enter (非編輯狀態)
                # 行為可以定義為開始編輯該單元格，或者移動到下一行
                # 這裡我們讓它開始編輯 (如果可編輯)
                if current_item and current_item.flags() & Qt.ItemIsEditable:
                    self.editItem(current_item)
                    event.accept()
                    return
                # 或者移動到下一行的第一個單元格
                # if current_row + 1 < self.rowCount():
                #     self.setCurrentCell(current_row + 1, 0)
                # event.accept()
                # return
        elif key == Qt.Key_Delete and not modifiers: # Delete without modifiers
            if is_a_full_row_selected:
                selected_row_indices = self._get_selected_full_rows_indices()
                if selected_row_indices:
                    # 從後往前刪除，避免索引變化問題
                    self.blockSignals(True)
                    num_deleted = 0
                    for row_idx in reversed(selected_row_indices):
                        self.removeRow(row_idx)
                        num_deleted +=1
                    self.blockSignals(False)
                    if num_deleted > 0:
                        self.renumber_vertical_headers()
                        self._data_modified = True
                        self.sceneDataChanged.emit()
                    event.accept()
                    return
            elif current_item and current_item.flags() & Qt.ItemIsEditable: # 清空單元格內容
                current_item.setText("")
                self._on_item_changed(current_item) # 手動觸發更改
                event.accept()
                return
        # ------------------------------------

        # Let the base class handle other key presses (like navigation)
        super().keyPressEvent(event)

    def mousePressEvent(self, event):
#         if event.button() == Qt.MiddleButton: # (这是功能二：表格定位小地图)
#             row_index = self.rowAt(event.pos().y())
#             if row_index >= 0:
#                 file_line_number = row_index + 1
#                 main_editor_window = self.window() # 获取父窗口 SceneEditorWindow
#                 if hasattr(main_editor_window, 'minimap_widget') and \
#                    hasattr(main_editor_window.minimap_widget, 'request_focus_on_line'):
#                     main_editor_window.minimap_widget.request_focus_on_line(file_line_number)
#                 event.accept()
#                 return # 中键点击已处理
        super().mousePressEvent(event) # 调用基类方法处理其他事件 (如左键选择)


    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton: # 确保是左键双击
            index = self.indexAt(event.pos()) # 获取双击位置的 QModelIndex
            if index.isValid(): # 确保点击在有效的单元格上
                row_index = index.row()
                file_line_number = row_index + 1 # 表格行是0-based, 文件行号是1-based
                
                main_editor_window = self.window() # 获取父窗口 SceneEditorWindow
                if hasattr(main_editor_window, 'minimap_widget') and \
                   hasattr(main_editor_window.minimap_widget, 'request_focus_on_line'):
                    main_editor_window.minimap_widget.request_focus_on_line(file_line_number)
                    print(f"Table double-clicked on row {row_index}: Requesting focus on line {file_line_number}") # Debug
                event.accept()
            else: # 如果点击在表格的空白区域
                super().mouseDoubleClickEvent(event)
        else:
            super().mouseDoubleClickEvent(event)

    def _is_texture_related_column(self, row, col):
        """
        判斷給定的行和列是否與紋理檔名相關。
        """
        if row < 0 or row >= self.rowCount() or col <= 0: # 第0列是指令，不直接包含紋理檔名
            return False

        command_item = self.item(row, 0)
        command_str = command_item.text().lower().strip() if command_item else ""

        if not command_str or command_str not in self._command_hints:
            return False

        hints = self._command_hints[command_str] # ["cmd", "param1", "param2", ...]
        # COMMAND_HINTS 中的參數索引是從1開始的（相對於hints列表），對應表格列索引也是從1開始
        # col 是 0-based 的表格列索引
        param_index_in_hints = col # 表格的第 col 列對應 hints 列表的第 col 個元素
                                     # (因為 hints[0] 是 "cmd    ", hints[1] 是第一個參數，對應表格第1列)

        if 0 < param_index_in_hints < len(hints): # 確保索引有效且不是指令本身
            param_name_hint = hints[param_index_in_hints].lower()
            # 判斷參數名是否暗示紋理檔名
            # 你可能需要根據 COMMAND_HINTS 的實際內容擴展這些關鍵字
            texture_keywords = ["tex", "texture", "file", "atlas", "base_name"] # base_name for skybox
            for keyword in texture_keywords:
                if keyword in param_name_hint:
                    # 額外排除一些可能誤判的情況
                    if "offset" not in param_name_hint and \
                       "angle" not in param_name_hint and \
                       "scale" not in param_name_hint and \
                       "mode" not in param_name_hint and \
                       "strength" not in param_name_hint and \
                       "threshold" not in param_name_hint:
                        # print(f"DEBUG: Column {col} (param: '{param_name_hint}') in row {row} (cmd: '{command_str}') IS texture related.")
                        return True
        # print(f"DEBUG: Column {col} in row {row} (cmd: '{command_str}') is NOT texture related.")
        return False

    def _on_current_cell_changed(self, currentRow, currentColumn, previousRow, previousColumn, 
                                 force_update_regardless_of_row_change=False):
        if currentRow >= 0:
            self._last_active_row = currentRow

        # ---  ---
        should_emit_scene_data_changed = False
        if force_update_regardless_of_row_change and self.needUpdate:
            should_emit_scene_data_changed = True
        elif currentRow != previousRow and self.needUpdate:
            should_emit_scene_data_changed = True
        if should_emit_scene_data_changed:
            # 只有當選中的行確實改變了，並且在之前的行上有數據被修改過 (needUpdate is True)
            # 才觸發場景數據變更的信號，進而更新預覽。
            if currentRow >= 0: # 確保新行是有效的（雖然 currentRow != previousRow 暗示了這一點）
                print(f"DEBUG: SceneTableWidget._on_current_cell_changed - Row changed from {previousRow} to {currentRow} AND needUpdate is True. Emitting sceneDataChanged.")
                self.sceneDataChanged.emit()
            
            self.needUpdate = False # 重置 needUpdate 標誌，因為更新已經被觸發（或即將被觸發）
        # -------------------------

        # 觸發延遲的表頭更新
        self._pending_header_update_row = currentRow 
        self.header_update_timer.start(150) # 150ms 延遲，可以調整

    def _perform_header_update(self):
        currentRow = self._pending_header_update_row
        if currentRow < 0 or currentRow >= self.rowCount():
            # 處理表格清空後或無效行時的表頭 (例如，在 load_scene_file 後)
            if self.rowCount() == 0: # 如果表格是空的
                if self.columnCount() < 1: self.setColumnCount(1)
                self.setHorizontalHeaderLabels(["Command"] + [f"P{i+1}" for i in range(self.columnCount() - 1)])
                self._resize_columns_to_header_labels()
            return

        # --- 正常的行選擇邏輯 ---
        command_item = self.item(currentRow, 0)
        command = ""
        if command_item:
            command_text = command_item.text()
            if command_text:
                command = command_text.lower().strip()
        
        hints = self._command_hints.get(command, [])
        current_col_count = self.columnCount()

        # 決定新表頭的內容和長度
        # 期望的列數至少是 hints 的長度，或者對於無 command/hints 的情況，至少是1
        num_cols_for_new_header = len(hints) if command and hints else 1
        if not (command and hints) and current_col_count > 1 : # 無命令或無提示，但表格本身有多列
            num_cols_for_new_header = max(num_cols_for_new_header, current_col_count)


        new_headers = []
        if not command: # 空指令行
            new_headers = ["Command"] + [f"P{i}" for i in range(1, num_cols_for_new_header)]
        elif not hints: # 有指令但無提示
            new_headers = ["Command"] + [f"P{i}" for i in range(1, num_cols_for_new_header)]
        else: # 有指令且有提示
            new_headers = [hints[i] if i < len(hints) else f"P{i}" for i in range(num_cols_for_new_header)]
        
        # 確保第一個是 "Command" (如果 new_headers 為空或第一個不對)
        if not new_headers and num_cols_for_new_header > 0: new_headers.append("Command")
        elif new_headers and new_headers[0].strip().lower() != "command" and hints and hints[0].strip().lower() != "cmd" :
            if new_headers[0].strip() == "": new_headers[0] = "Command" # 如果是空則替換
            # 否則，如果hints[0]不是cmd，則可能 new_headers[0] 已經是參數了，這時應該在前面插入 "Command"
            # 但COMMAND_HINTS 的設計是第一個總是 " cmd "，所以這種情況理論上不該發生
        elif new_headers and new_headers[0].strip().lower() != "command" and not (hints and hints[0].strip().lower() == "cmd"):
             new_headers[0] = "Command" # 強制第一個為 Command

        # --- 更新列數和表頭 ---
        # 1. 列數只增不減：新的列數是當前列數和新表頭要求列數中的較大者。
        final_col_count = max(current_col_count, len(new_headers))
        
        if final_col_count > current_col_count:
            self.setColumnCount(final_col_count)
            # print(f"DEBUG: Increased column count to {final_col_count}")

        # 2. 準備最終的表頭標籤列表，長度必須與 final_col_count 匹配
        final_header_labels = []
        for i in range(final_col_count):
            if i < len(new_headers):
                final_header_labels.append(new_headers[i])
            else: # 如果 final_col_count > len(new_headers)，用 Px 填充
                final_header_labels.append(f"P{i}") 
        
        # 3. 比較並設置表頭
        current_header_texts_for_compare = [self.horizontalHeaderItem(c).text() if self.horizontalHeaderItem(c) else "" for c in range(self.columnCount())]
        if final_header_labels != current_header_texts_for_compare:
            self.setHorizontalHeaderLabels(final_header_labels)
            self._resize_columns_to_header_labels()
            # print(f"DEBUG: Headers updated. Count: {self.columnCount()}, Labels: {final_header_labels}")

    def _on_item_changed(self, item):
        # Mark data as modified and flag that an update is needed
        # The actual sceneDataChanged signal is emitted when the row changes (_on_current_cell_changed)
        self._data_modified = True
        self.needUpdate = True # Mark that an update *should* happen when row changes
#         print(f"DEBUG: Table item changed at row {item.row()}, col {item.column()}, text: '{item.text()}'")
#         self.sceneDataChanged.emit() # <--- 確保這裡發射信號
        # >>> 新增：判斷是否是紋理相關的變更 <<<
        if item: # 確保 item 不是 None
            row = item.row()
            col = item.column()
            if self._is_texture_related_column(row, col):
                # print(f"DEBUG: Texture related change detected at row {row}, col {col}. Emitting textureRelatedChangeOccurred.") # Debug
                self.textureRelatedChangeOccurred.emit()
            # else:
                # print(f"DEBUG: Non-texture related change at row {row}, col {col}.") # Debug
        # >>> 結束新增 <<<
        
# --- Main Editor Window ---
class OsmImportDialog(QtWidgets.QDialog):
    """OSM 沿線建物生成對話框（docs/osm_buildings_research.md 第 3 步）。

    收集經緯度/半徑等參數;「生成」以 Accepted 關閉後由主視窗執行,
    「清除」直接移除表格中的 auto-osm 區塊。
    """
    def __init__(self, editor_window):
        super().__init__(editor_window)
        self._editor = editor_window
        self.setWindowTitle("OSM 沿線建物")
        from PyQt5.QtGui import QDoubleValidator

        form = QtWidgets.QFormLayout(self)
        self.lat_edit = QtWidgets.QLineEdit("25.0936")
        self.lat_edit.setValidator(QDoubleValidator(-90.0, 90.0, 7, self))
        self.lon_edit = QtWidgets.QLineEdit("121.5264")
        self.lon_edit.setValidator(QDoubleValidator(-180.0, 180.0, 7, self))
        form.addRow("中心緯度", self.lat_edit)
        form.addRow("中心經度", self.lon_edit)

        self.radius_combo = QtWidgets.QComboBox()
        for v in (50.0, 100.0, 150.0, 300.0, 500.0):
            self.radius_combo.addItem(f"{v:.0f} m", v)
        self.radius_combo.setCurrentIndex(3)
        form.addRow("查詢半徑", self.radius_combo)

        self.levels_spin = QtWidgets.QSpinBox()
        self.levels_spin.setRange(1, 30); self.levels_spin.setValue(3)
        form.addRow("無標籤預設層數", self.levels_spin)

        self.min_area_spin = QtWidgets.QDoubleSpinBox()
        self.min_area_spin.setRange(0.0, 1000.0); self.min_area_spin.setValue(20.0)
        self.min_area_spin.setSuffix(" m2")
        form.addRow("最小建物面積", self.min_area_spin)

        self.basemap_check = QtWidgets.QCheckBox("同時生成淡化底圖（map 行）")
        self.basemap_check.setChecked(True)
        form.addRow(self.basemap_check)

        self.subscene_check = QtWidgets.QCheckBox("輸出到子場景檔（產生 import 行供母場景嵌入）")
        self.subscene_check.setChecked(False)
        form.addRow(self.subscene_check)

        note = QtWidgets.QLabel(
            "直接插入：區塊放檔案最前，重新生成會先清掉舊區塊。\n"
            "子場景檔：整檔覆寫，import 行自動複製到剪貼簿，\n"
            "貼到母場景 latlon 行之後即嵌入（母場景底圖優先）。\n"
            "資料 © OpenStreetMap contributors (ODbL)")
        note.setStyleSheet("color: gray;")
        form.addRow(note)

        btn_row = QtWidgets.QHBoxLayout()
        self.generate_btn = QtWidgets.QPushButton("生成")
        self.generate_btn.setDefault(True)
        self.generate_btn.clicked.connect(self.accept)
        clear_btn = QtWidgets.QPushButton("清除 auto-osm 區塊")
        clear_btn.clicked.connect(self._on_clear)
        cancel_btn = QtWidgets.QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.generate_btn)
        btn_row.addWidget(clear_btn)
        btn_row.addWidget(cancel_btn)
        form.addRow(btn_row)

    def _on_clear(self):
        removed = self._editor.table_widget.remove_auto_osm_rows()
        QMessageBox.information(self, "OSM 沿線建物",
                                f"已移除 {removed} 行 auto-osm 區塊。" if removed
                                else "表格中沒有 auto-osm 區塊。")

    def params(self):
        return {
            "lat": float(self.lat_edit.text()),
            "lon": float(self.lon_edit.text()),
            "radius": self.radius_combo.currentData(),
            "default_levels": float(self.levels_spin.value()),
            "min_area": self.min_area_spin.value(),
            "basemap": self.basemap_check.isChecked(),
            "subscene": self.subscene_check.isChecked(),
        }


class SceneEditorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(EDITOR_WINDOW_TITLE)
        self.setGeometry(100, 100, INITIAL_WINDOW_WIDTH, INITIAL_WINDOW_HEIGHT)
        # editor_settings.json 是隨 repo 附的預設值,只讀不寫;
        # 個人狀態(最後開啟的場景、各場景視角)寫到 .gitignore 排除的本機檔,避免看場景就弄髒 repo
        self.default_settings_filepath = "editor_settings.json"
        self.settings_filepath = "editor_settings.local.json"
        self._scene_views = {}  # {場景檔絕對路徑: 視角設定}
        self._current_scene_filepath = None

        self._force_texture_reload_on_next_preview_update = True # 初始載入時強制重載

        # >>> 新增：用於存儲從全局設定檔載入的“預設”視角參數 <<<
        self._default_minimap_settings = {
            'center_x': 0.0,
            'center_z': 0.0,
            'range': minimap_renderer.DEFAULT_MINIMAP_RANGE
        }
        self._default_preview_camera_settings = {
            'position': [10.0, 5.0, 10.0],
            'yaw': -135.0,
            'pitch': -20.0
        }
        # >>> 結束新增 <<<
        self._current_scene_specific_settings_str = None
        self._preview_update_pending = False
        # 重新整理預覽時沿用的資源
        self._object_buffer_pool = {}   # {物件類別: {解析出的參數: [已含緩衝區 ID 的資料, ...]}}
        self._world_vertex_cache = {}   # 見 renderer.create_static_batches

        # Pygame/Loader Init
        pygame.init()
        pygame.font.init()
        # --- 新增：為編輯器設置一個最小的 Pygame 顯示模式 ---
        try:
            # 創建一個1x1像素的不可見窗口，僅用於初始化顯示子系統
            # 這對於需要 video mode 的 Pygame Surface 操作（如 convert_alpha）是必要的
            # 在 Qt 環境中，這個 Pygame 窗口實際上不會被看到或使用
            pygame.display.set_mode((1, 1), pygame.NOFRAME | pygame.HIDDEN) 
            # 或者，如果上面的組合不起作用，可以嘗試僅用 OPENGL，但QGLWidget應該處理GL上下文
            # pygame.display.set_mode((1, 1), pygame.OPENGL | pygame.HIDDEN)
            print("Scene Editor: Pygame display mode set (1x1 hidden) for surface operations.")
        except pygame.error as e:
            print(f"Scene Editor Warning: Could not set minimal Pygame display mode: {e}")
            print("                 Surface operations like convert_alpha() might fail in texture_loader.")
        # ----------------------------------------------------
        
        try:
            # print("Pygame font/mixer initialized for editor (no display mode set).") #R
            pass
        except pygame.error as e:
            print(f"Warning: Could not initialize Pygame subsystems: {e}")
            
            
        scene_parser.set_texture_loader(texture_loader) # Pass loader to parser

        # Font setup
        try:
            editor_hud_font = pygame.font.SysFont(None, 24)
            renderer.set_hud_font(editor_hud_font)
            if renderer.grid_label_font:
                minimap_renderer.set_grid_label_font(renderer.grid_label_font)
            if renderer.coord_label_font:
                minimap_renderer.set_coord_label_font(renderer.coord_label_font)
        except Exception as e:
            print(f"Editor Warning: Could not initialize/set fonts: {e}")
            renderer.set_hud_font(None)
            minimap_renderer.set_grid_label_font(None)
            minimap_renderer.set_coord_label_font(None)

        # UI Setup
        self._setup_ui_with_docks()
        self._setup_menu()
        self._setup_status_bar()

        # GL Init Signals
        self._minimap_gl_ready = False
        self._preview_gl_ready = False
        self.minimap_widget.glInitialized.connect(self._on_minimap_gl_ready)
        self.preview_widget.glInitialized.connect(self._on_preview_gl_ready)

        print("Scene Editor Initialized.")

    def _update_window_title(self):
        """Updates the window title based on the current file and modified state."""
        base_title = EDITOR_WINDOW_TITLE
        filename_part = "Untitled"
        if self._current_scene_filepath:
            filename_part = os.path.basename(self._current_scene_filepath)
        
        modified_indicator = "*" if self.table_widget.is_modified() else ""
        
        self.setWindowTitle(f"{base_title} - {filename_part}{modified_indicator}")
        
    def _save_settings(self):
        """
        Saves global editor settings to editor_settings.local.json.
        Scene-specific settings are handled during scene file saving.
        """
        global_settings = {}
        try:
            # 1. 保存全局視窗和 Dock 佈局 (如果實現了)
            # global_settings['window_geometry'] = self.saveGeometry().toBase64().data().decode()
            # global_settings['window_state'] = self.saveState().toBase64().data().decode()

            # 2. 保存“新檔案/無特定設定時的預設”視角和小地圖參數
            #    這些可以是用戶最後一次調整的全局預設，或者是一個固定的出廠預設
            #    這裡我們保存當前 _default_xxx_settings 的值
            global_settings['default_minimap'] = self._default_minimap_settings.copy()
            global_settings['default_preview_camera'] = self._default_preview_camera_settings.copy()

            # 3. 保存最後開啟的場景檔案路徑
            if self._current_scene_filepath:
                global_settings['last_scene_file'] = self._current_scene_filepath
            elif 'last_scene_file' in global_settings: # 如果之前有但現在沒有了
                del global_settings['last_scene_file']

            # 4. 各場景的視角
            global_settings['scene_views'] = self._scene_views

            with open(self.settings_filepath, 'w', encoding='utf-8') as f:
                json.dump(global_settings, f, indent=4)
            self.statusBar.showMessage("全局編輯器設定已儲存。", 2000)
            return True
        except Exception as e:
            print(f"錯誤：儲存全局編輯器設定到 '{self.settings_filepath}' 失敗: {e}")
            self.statusBar.showMessage("儲存全局編輯器設定失敗。", 3000)
            return False
        
    def _load_settings(self):
        """
        Loads global editor settings from editor_settings.local.json (falls back to editor_settings.json).
        Scene-specific settings are loaded after a scene file is opened.
        """
        filepath = self.settings_filepath
        if not os.path.exists(filepath):
            filepath = self.default_settings_filepath
        if not os.path.exists(filepath):
            self.statusBar.showMessage("未找到全局編輯器設定檔，使用預設值。", 2000)
            # 確保使用程式碼中的預設值
            self._apply_default_view_settings_to_widgets()
            return False

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                global_settings = json.load(f)

            # 1. 載入並應用全局視窗和 Dock 佈局 (如果實現了)
            # if 'window_geometry' in global_settings: self.restoreGeometry(QByteArray.fromBase64(global_settings['window_geometry'].encode()))
            # if 'window_state' in global_settings: self.restoreState(QByteArray.fromBase64(global_settings['window_state'].encode()))

            # 2. 載入“新檔案/無特定設定時的預設”視角和小地圖參數
            if 'default_minimap' in global_settings:
                self._default_minimap_settings.update(global_settings['default_minimap'])
            if 'default_preview_camera' in global_settings:
                self._default_preview_camera_settings.update(global_settings['default_preview_camera'])
            
            # 3. 載入最後開啟的場景檔案路徑
            self._current_scene_filepath = global_settings.get('last_scene_file')
            self._scene_views = dict(global_settings.get('scene_views') or {})
            # print(f"全局設定：last_scene_file 設為 '{self._current_scene_filepath}'")

            # 4. 將載入的（或程式碼中的）預設視角應用到 widget
            #    這樣在載入初始場景前，widget 就有了一個基礎視角
            self._apply_default_view_settings_to_widgets()

            self.statusBar.showMessage("全局編輯器設定已載入。", 2000)
            return True
        except Exception as e:
            print(f"錯誤：載入全局編輯器設定從 '{filepath}' 失敗: {e}")
            self.statusBar.showMessage("載入全局編輯器設定失敗。", 3000)
            self._apply_default_view_settings_to_widgets() # 出錯也使用預設
            return False

    def _remember_current_view(self):
        """記下目前場景的視角(隨 _save_settings 寫入本機設定檔,不寫進場景檔)。"""
        if not self._current_scene_filepath:
            return
        view_json = self._get_current_scene_specific_settings_as_json_str()
        if view_json:
            self._scene_views[os.path.abspath(self._current_scene_filepath)] = json.loads(view_json)

    def _view_settings_for(self, filepath, embedded_settings):
        """場景的起始視角:先用本機記住的,沒有才用場景檔內嵌的。"""
        view = self._scene_views.get(os.path.abspath(filepath)) if filepath else None
        return json.dumps(view) if view else embedded_settings

    def _apply_scene_specific_settings(self, settings_str: str | None):
        """
        嘗試解析從場景檔案中提取的設定字串，並應用到小地圖和3D預覽。
        如果解析失敗或設定不完整，則對應部分會保留其當前值（可能是全局預設）。
        """
        if not settings_str:
            # print("DEBUG: 沒有內嵌的場景特定設定可供應用。")
            # 在這種情況下，widget 應該已經被設置為全局預設了
            self._apply_default_view_settings_to_widgets() # 確保使用預設
            return

        try:
            # 這裡假設直接存儲 JSON 字串，如果用了 Base64，需要先解碼
            # settings_dict = json.loads(base64.b64decode(settings_str).decode('utf-8'))
            settings_dict = json.loads(settings_str)
            print(f"資訊: 成功解析場景特定設定: {settings_dict}")

            # 應用小地圖設定 (如果存在，則覆蓋全局預設)
            if 'minimap' in settings_dict:
                mm_settings = settings_dict['minimap']
                self.minimap_widget._view_center_x = mm_settings.get('center_x', self._default_minimap_settings['center_x'])
                self.minimap_widget._view_center_z = mm_settings.get('center_z', self._default_minimap_settings['center_z'])
                self.minimap_widget._view_range = mm_settings.get('range', self._default_minimap_settings['range'])
            else: # 場景特定設定中沒有小地圖部分，使用全局預設
                self.minimap_widget._view_center_x = self._default_minimap_settings['center_x']
                self.minimap_widget._view_center_z = self._default_minimap_settings['center_z']
                self.minimap_widget._view_range = self._default_minimap_settings['range']

            # 應用3D預覽攝影機設定 (如果存在，則覆蓋全局預設)
            if 'preview_camera' in settings_dict:
                cam_settings = settings_dict['preview_camera']
                cam = self.preview_widget._camera
                cam.base_position = np.array(cam_settings.get('position', self._default_preview_camera_settings['position']), dtype=float)
                cam.yaw = cam_settings.get('yaw', self._default_preview_camera_settings['yaw'])
                cam.pitch = cam_settings.get('pitch', self._default_preview_camera_settings['pitch'])
            else: # 場景特定設定中沒有攝影機部分，使用全局預設
                cam = self.preview_widget._camera
                cam.base_position = np.array(self._default_preview_camera_settings['position'], dtype=float)
                cam.yaw = self._default_preview_camera_settings['yaw']
                cam.pitch = self._default_preview_camera_settings['pitch']
            
            self.minimap_widget.update()
            self.preview_widget.update()
            self.statusBar.showMessage("已應用場景特定編輯器視角設定。", 2000)

        except Exception as e:
            print(f"錯誤：解析或應用場景特定設定時失敗: {e}")
            QMessageBox.warning(self, "設定錯誤", f"場景檔案中的編輯器設定已損壞或不完整。\n錯誤: {e}\n將使用預設視角。")
            # 出錯時，確保使用全局預設值
            self._apply_default_view_settings_to_widgets()

    def _apply_default_view_settings_to_widgets(self):
        """將 self._default_xxx_settings 中的預設值應用到小地圖和預覽窗口。"""
        # print("DEBUG: 正在應用全局預設視角到 Widgets。")
        self.minimap_widget._view_center_x = self._default_minimap_settings['center_x']
        self.minimap_widget._view_center_z = self._default_minimap_settings['center_z']
        self.minimap_widget._view_range = self._default_minimap_settings['range']

        cam = self.preview_widget._camera
        cam.base_position = np.array(self._default_preview_camera_settings['position'], dtype=float)
        cam.yaw = self._default_preview_camera_settings['yaw']
        cam.pitch = self._default_preview_camera_settings['pitch']
        
        self.minimap_widget.update()
        self.preview_widget.update()

    def _get_current_scene_specific_settings_as_json_str(self):
        """收集當前小地圖和3D預覽的視角參數，打包成JSON字串。"""
        scene_settings = {
            'minimap': {
                'center_x': self.minimap_widget._view_center_x,
                'center_z': self.minimap_widget._view_center_z,
                'range': self.minimap_widget._view_range
            },
            'preview_camera': {
                'position': list(self.preview_widget._camera.base_position),
                'yaw': self.preview_widget._camera.yaw,
                'pitch': self.preview_widget._camera.pitch
            }
        }
        try:
            # 為了嵌入註解，可以考慮 Base64 編碼，但我們先直接用 JSON 字串
            # json_str = json.dumps(scene_settings, sort_keys=True) # 使用 sort_keys 讓輸出更穩定
            # return base64.b64encode(json_str.encode('utf-8')).decode('ascii')
            return json.dumps(scene_settings) # 直接返回 JSON 字串
        except Exception as e:
            print(f"錯誤：序列化場景特定設定為 JSON 時失敗: {e}")
            return None
    # >>> 結束新輔助方法 <<<

    def _check_all_gl_ready(self):
        if self._minimap_gl_ready and self._preview_gl_ready:
            print("All OpenGL Widgets Initialized. Loading initial scene...")
            # --- 修改：先載入設定檔 ---
            self._load_settings()  # 這會嘗試設定 self._current_scene_filepath
            # -----------------------
            self.load_initial_scene()

    def _on_minimap_gl_ready(self):
        self._minimap_gl_ready = True
        self._check_all_gl_ready()

    def _on_preview_gl_ready(self):
        self._preview_gl_ready = True
        self._check_all_gl_ready()

    def _setup_ui_with_docks(self):
        self.setDockOptions(QMainWindow.AllowNestedDocks | QMainWindow.AllowTabbedDocks | QMainWindow.AnimatedDocks)

        # Table Dock
        self.table_dock = QDockWidget("Scene Editor", self)
        self.table_widget = SceneTableWidget(self.table_dock)
        self.table_dock.setWidget(self.table_widget)
        self.table_dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.table_dock)

        # Minimap Dock
        self.minimap_dock = QDockWidget("Minimap", self)
        self.minimap_widget = MinimapGLWidget(self.minimap_dock)
        self.minimap_dock.setWidget(self.minimap_widget)
        self.minimap_dock.setAllowedAreas(Qt.AllDockWidgetAreas) # Allow more flexibility
        self.addDockWidget(Qt.RightDockWidgetArea, self.minimap_dock)

        # 3D Preview Dock
        self.preview_dock = QDockWidget("3D Preview", self)
        self.preview_widget = PreviewGLWidget(self.preview_dock)
        self.preview_dock.setWidget(self.preview_widget)
        self.preview_dock.setAllowedAreas(Qt.AllDockWidgetAreas)
        # Stack preview below minimap initially
        self.splitDockWidget(self.minimap_dock, self.preview_dock, Qt.Vertical)

        # Set initial sizes (adjust ratios as needed)
        self.resizeDocks([self.table_dock], [int(self.width() * 0.4)], Qt.Horizontal)
        self.resizeDocks([self.minimap_dock, self.preview_dock], [int(self.height() * 0.5), int(self.height() * 0.5)], Qt.Vertical)

        # Connect table changes to update previews
        self.table_widget.sceneDataChanged.connect(self.update_previews)
        
        # 確保有這條連接，用於觸發高亮和參數提示更新
        self.table_widget.currentCellChanged.connect(self._on_table_selection_changed)

        self.table_widget.textureRelatedChangeOccurred.connect(self._handle_texture_related_change)
        
        self.minimap_widget.center3DPreviewAt.connect(self.preview_widget.set_camera_xz_position)
        
        # --- 新增：連接 itemChanged 用於標題更新 ---
        self.table_widget.itemChanged.connect(self._on_table_item_changed_for_title)
        # -----------------------------------------

        self.table_widget.f7TuningModeChanged.connect(self.minimap_widget.update_f7_tuning_target)

    # >>> 新增處理函數 <<<
    def _handle_texture_related_change(self):
        """當表格報告紋理相關的變更時，設置強制重載紋理的標記。"""
        # print("DEBUG SceneEditorWindow: Received textureRelatedChangeOccurred signal. Setting force_texture_reload flag.") # Debug
        self._force_texture_reload_on_next_preview_update = True
        # 通常，這個信號發出後，很快就會有 sceneDataChanged 信號（如果行也變了）
        # 或者如果行沒變，但需要立即更新，可能需要手動觸發 update_previews。
        # 但目前的邏輯是 _on_item_changed 會設 needUpdate，_on_current_cell_changed 會發 sceneDataChanged
        # 所以這裡可能不需要額外觸發。
    # >>> 結束新增 <<<

    def _on_table_item_changed_for_title(self, item):
        """Called when a table item is changed, updates the window title if modified."""
        if self.table_widget.is_modified(): # is_modified 應該由 table_widget._on_item_changed 設置
            self._update_window_title()
            
    def _setup_menu(self):
        menubar = self.menuBar()
        # File Menu
        file_menu = menubar.addMenu('&File')

        # --- 新增：Open Action ---
        open_action = QAction('&Open...', self)
        open_action.setShortcut(QKeySequence.Open)
        open_action.setStatusTip('Open scene file')
        open_action.triggered.connect(self.open_scene_file_dialog)
        file_menu.addAction(open_action)
        # ------------------------

        # --- 修改：Save Action ---
        save_action = QAction('&Save', self)
        save_action.setShortcut(QKeySequence.Save)
        save_action.setStatusTip('Save current scene file')
        save_action.triggered.connect(self.save_current_scene_file) # 改為調用新方法
        file_menu.addAction(save_action)
        # -----------------------

        # --- 新增：Save As Action ---
        save_as_action = QAction('Save &As...', self)
        save_as_action.setShortcut(QKeySequence.SaveAs)
        save_as_action.setStatusTip('Save current scene to a new file')
        save_as_action.triggered.connect(self.save_scene_file_as_dialog)
        file_menu.addAction(save_as_action)
        # -------------------------

        # --- 修改：Reload Action ---
        reload_action = QAction('&Reload', self)
        reload_action.setShortcut(QKeySequence.Refresh)
        reload_action.setStatusTip('Reload current scene file from disk')
        reload_action.triggered.connect(self.ask_reload_current_scene) # 改為調用新方法
        file_menu.addAction(reload_action)
        # ------------------------

        file_menu.addSeparator()

        export_web_action = QAction('匯出成網頁(&W)...', self)
        export_web_action.setStatusTip('把目前編輯的路線打包成單一 HTML，不需安裝即可在瀏覽器開車')
        export_web_action.triggered.connect(self.export_web_dialog)
        file_menu.addAction(export_web_action)

        file_menu.addSeparator()

        exit_action = QAction('&Exit', self)
        exit_action.setShortcut(QKeySequence.Quit) # Use standard shortcut (Ctrl+Q)
        exit_action.setStatusTip('Exit application')
        exit_action.triggered.connect(self.close) # Connect to QMainWindow.close
        file_menu.addAction(exit_action)

        # --- 新增：Edit Menu (用於複製貼上) ---
        edit_menu = menubar.addMenu('&Edit')
        copy_action = QAction('&Copy Rows', self)
        copy_action.setShortcut(QKeySequence.Copy)
        copy_action.setStatusTip('Copy selected rows')
        copy_action.triggered.connect(self.table_widget.copy_selected_rows) # Connect to table method
        edit_menu.addAction(copy_action)

        paste_action = QAction('&Paste Rows (Insert)', self)
        paste_action.setShortcut(QKeySequence.Paste)
        paste_action.setStatusTip('Paste rows from clipboard, inserting below selection')
        paste_action.triggered.connect(self.table_widget.paste_rows) # Connect to table method
        edit_menu.addAction(paste_action)
        # ------------------------------------

        # --- 新增：Tools Menu (OSM 自動生成沿線建物) ---
        tools_menu = menubar.addMenu('&Tools')
        osm_action = QAction('OSM 沿線建物(&O)...', self)
        osm_action.setStatusTip('從 OpenStreetMap 生成沿線建物與淡化底圖')
        osm_action.triggered.connect(self.open_osm_import_dialog)
        tools_menu.addAction(osm_action)
        # ------------------------------------

        # View Menu (for toggling docks)
        view_menu = menubar.addMenu('&View')
        view_menu.addAction(self.table_dock.toggleViewAction())
        view_menu.addAction(self.minimap_dock.toggleViewAction())
        view_menu.addAction(self.preview_dock.toggleViewAction())
        view_menu.addSeparator()
        self.sound_action = QAction('播放場景聲音(&S)', self)
        self.sound_action.setCheckable(True)
        self.sound_action.setStatusTip('以 3D 預覽的攝影機位置播放 sound 指令的聲音')
        self.sound_action.toggled.connect(self._on_sound_toggled)
        view_menu.addAction(self.sound_action)
        audition_action = QAction('試聽選取的聲音(&A)', self)
        audition_action.setShortcut('F6')
        audition_action.setStatusTip('播放目前這一行 sound、turnoutsound 或 vehiclesound 指令的檔案')
        audition_action.triggered.connect(self.audition_selected_sound)
        view_menu.addAction(audition_action)

    # --- 匯出成單一 HTML（File 選單） ---
    def export_web_dialog(self):
        scene_path = self._current_scene_filepath or self.table_widget.get_current_filepath() or SCENE_FILE
        scene_path = os.path.abspath(scene_path)
        output_path, _ = QFileDialog.getSaveFileName(
            self, "匯出成網頁", os.path.splitext(scene_path)[0] + ".html", "網頁 (*.html)")
        if not output_path:
            return
        try:
            size, missing = self._export_web(scene_path, output_path)
        except (web_export.ExportError, OSError) as e:
            QMessageBox.warning(self, "匯出成網頁", f"匯出失敗：{e}")
            return
        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "匯出成網頁", f"匯出時發生未預期的錯誤：{e}")
            return
        message = f"已匯出 {os.path.basename(output_path)}（{size / 1e6:.1f} MB）。"
        if missing:
            message += "\n\n找不到以下紋理，已用單色代替：\n" + "、".join(missing)
        answer = QMessageBox.question(self, "匯出成網頁", message + "\n\n要現在用瀏覽器開啟嗎？")
        if answer == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl.fromLocalFile(output_path))

    def _export_web(self, scene_path, output_path):
        """匯出表格目前的內容（含未存檔的修改），返回 (檔案大小, 找不到的紋理)。"""
        # 另外解析一份不含 OpenGL 資源的場景，才能在背景執行緒處理
        scene = scene_parser.parse_scene_from_lines(
            self.table_widget.get_scene_lines(), os.path.dirname(scene_path),
            os.path.basename(scene_path), load_textures=False)
        title = os.path.splitext(os.path.basename(output_path))[0]
        progress = QtWidgets.QProgressDialog("正在匯出，請稍候…", None, 0, 0, self)
        progress.setWindowTitle("匯出成網頁")
        progress.setWindowModality(Qt.WindowModal)
        progress.setWindowFlag(Qt.WindowCloseButtonHint, False)
        progress.setMinimumDuration(0)
        progress.show()
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                task = pool.submit(web_export.export_scene, scene, output_path, title)
                while not task.done():
                    QApplication.processEvents()
                    time.sleep(0.02)
                return task.result()
        finally:
            progress.reset()

    # --- OSM 自動生成沿線建物（Tools 選單） ---
    def open_osm_import_dialog(self):
        if getattr(self, "_osm_dialog", None) is None:
            self._osm_dialog = OsmImportDialog(self)
        # 預填優先序:1) 場景有 latlon 錨點 → 小地圖指標最後所指位置的經緯度
        #            2) 現有 auto-osm 區塊的 origin
        prefilled = False
        scene_for_geo = getattr(self.minimap_widget, "_scene_data", None)
        if scene_for_geo is not None and getattr(scene_for_geo, "geo_anchor", None):
            pos = self.minimap_widget.get_last_mouse_world_pos()
            if pos is None:
                pos = (self.minimap_widget._view_center_x, self.minimap_widget._view_center_z)
            ll = scene_for_geo.world_to_latlon(pos[0], pos[1])
            if ll:
                self._osm_dialog.lat_edit.setText(f"{ll[0]:.6f}")
                self._osm_dialog.lon_edit.setText(f"{ll[1]:.6f}")
                prefilled = True
        if not prefilled:
            import re
            for r in range(self.table_widget.rowCount()):
                text = self.table_widget.get_row_text(r)
                if text.startswith("# auto-osm begin"):
                    m = re.search(r"origin=\(([-0-9.]+),([-0-9.]+)\)", text)
                    if m:
                        self._osm_dialog.lat_edit.setText(m.group(1))
                        self._osm_dialog.lon_edit.setText(m.group(2))
                    break
        if self._osm_dialog.exec_() == QtWidgets.QDialog.Accepted:
            try:
                params = self._osm_dialog.params()
            except ValueError:
                QMessageBox.warning(self, "OSM 沿線建物", "經緯度格式無效。")
                return
            self._run_osm_import(params)

    def _run_osm_import(self, p):
        tools_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        try:
            import osm_buildings as osmb
            import osm_basemap as osmm
        except Exception as e:
            QMessageBox.warning(self, "OSM 沿線建物", f"無法載入 tools 模組: {e}")
            return

        lat, lon, radius = p["lat"], p["lon"], p["radius"]
        subscene = p.get("subscene", False)

        # 子場景模式:查詢中心 = 子場景原點 (0,0),嵌入定位交給 import 經緯度形式。
        # 直接插入模式:場景有 latlon 錨點時,產物用錨點換算世界座標對齊既有軌道;
        # 沒有錨點時維持舊行為(查詢中心 = 世界 (0,0))。
        scene_for_geo = getattr(self.minimap_widget, "_scene_data", None)
        anchor = getattr(scene_for_geo, "geo_anchor", None) if scene_for_geo else None
        if subscene:
            anchor = None
            ax, az, origin_lat, origin_lon = 0.0, 0.0, lat, lon
        elif anchor:
            ax, az, origin_lat, origin_lon = anchor
        else:
            ax, az, origin_lat, origin_lon = 0.0, 0.0, lat, lon

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            dlat = radius / osmb.METERS_PER_DEG_LAT
            dlon = radius / (osmb.METERS_PER_DEG_LON_EQUATOR * np.cos(np.radians(lat)))
            query = osmb.build_overpass_query(lat - dlat, lon - dlon,
                                              lat + dlat, lon + dlon, 60)
            data = osmb.fetch_overpass(query, osmb.DEFAULT_API_URL,
                                       osmb.DEFAULT_CACHE_DIR, True, 60)
            buildings = osmb.buildings_from_overpass(
                data, origin_lat, origin_lon, p["min_area"], 3.0, p["default_levels"])
            if anchor:
                buildings = [(bx + ax, bz + az, w, d, ry, h, src)
                             for (bx, bz, w, d, ry, h, src) in buildings]
            comment = f"origin=({lat:.6f},{lon:.6f}) radius={radius:.0f}m"
            if anchor:
                comment += " anchored"
            lines = osmb.format_building_lines(buildings, comment)

            if p["basemap"]:
                zoom = osmm.auto_zoom(lat)
                img, cx, cz, scale = osmm.build_basemap(
                    lat, lon, radius * 2.0, zoom, origin_lat, origin_lon,
                    osmm.DEFAULT_TILE_URL, osmm.DEFAULT_CACHE_DIR,
                    0.7, 0.55, 64)
                map_name = f"map_osm_{lat:.4f}_{lon:.4f}.png"
                os.makedirs("textures", exist_ok=True)
                img.save(os.path.join("textures", map_name))
                lines.insert(2, f"map {map_name} {cx + ax:.2f} {cz + az:.2f} {scale:.4f}")

            if subscene:
                # 寫獨立子場景檔,母場景用「import 檔名 緯度 經度」嵌入
                QApplication.restoreOverrideCursor()
                default_path = os.path.join(os.getcwd(), f"osm_{lat:.4f}_{lon:.4f}.txt")
                fname, _ = QFileDialog.getSaveFileName(
                    self, "輸出 OSM 子場景檔", default_path, "Scene Files (*.txt)")
                if not fname:
                    self.statusBar.showMessage("已取消輸出子場景檔。", 4000)
                    return
                import_line = f"import {os.path.basename(fname)} {lat:.6f} {lon:.6f}"
                header = [
                    "# OSM 子場景(編輯器自動生成;重新生成會覆寫整個檔案)",
                    "# 複製下行到母場景(放在母場景 latlon 行之後)以嵌入:",
                    f"# {import_line}",
                    f"latlon {lat:.6f} {lon:.6f}",
                ]
                with open(fname, "w", encoding="utf-8") as f_sub:
                    f_sub.write("\n".join(header + lines) + "\n")
                QApplication.clipboard().setText(import_line)
                self.statusBar.showMessage(
                    f"已寫入 {os.path.basename(fname)}（{len(buildings)} 棟"
                    + ("＋底圖" if p["basemap"] else "")
                    + "）;import 行已複製到剪貼簿", 10000)
            else:
                removed = self.table_widget.remove_auto_osm_rows()
                self.table_widget.insert_text_lines(lines, 0)
                msg = f"OSM 生成完成：{len(buildings)} 棟建物"
                if p["basemap"]: msg += "＋淡化底圖"
                if anchor: msg += "（已用 latlon 錨點對齊世界座標）"
                if removed: msg += f"（已先移除舊區塊 {removed} 行）"
                self.statusBar.showMessage(msg, 8000)
        except Exception as e:
            QMessageBox.warning(self, "OSM 生成失敗", str(e))
        finally:
            QApplication.restoreOverrideCursor()

    def _setup_status_bar(self):
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        self.statusBar.showMessage("Ready", 3000) # Initial message

    def load_initial_scene(self):
        self._force_texture_reload_on_next_preview_update = True
        
        # 優先使用從全局設定中讀取的 self._current_scene_filepath
        filepath_to_load = None
        if self._current_scene_filepath and os.path.exists(self._current_scene_filepath):
            filepath_to_load = self._current_scene_filepath
        else:
            # 如果全局設定中的路徑無效，或根本沒有，則嘗試預設的 SCENE_FILE
            if self._current_scene_filepath: # 之前有路徑但現在無效了
                print(f"警告: 上次開啟的場景檔案 '{self._current_scene_filepath}' 未找到。")
            filepath_to_load = SCENE_FILE 
            if not os.path.exists(filepath_to_load):
                print(f"警告: 預設場景檔案 '{SCENE_FILE}' 也未找到。編輯器將以空場景啟動。")
                # 即使預設檔案不存在，也應設置 self._current_scene_filepath 為 None
                # 並讓 table_widget 處理空狀態
                self._current_scene_filepath = None 

        # >>> 修改：接收 load_scene_file 返回的設定字串 <<<
        success, extracted_settings = self.table_widget.load_scene_file(filepath_to_load)
#         self._current_scene_specific_settings_str = extracted_settings if success else None
        # >>> 結束修改 <<<


        if success:
            self._current_scene_filepath = self.table_widget.get_current_filepath()
            if self._current_scene_filepath:
                 self.statusBar.showMessage(f"已載入 '{os.path.basename(self._current_scene_filepath)}'", 5000)
            else:
                 self.statusBar.showMessage("新場景已準備就緒 (未命名)", 5000)
            # 關鍵：根據提取的設定或全局預設，初始化/重置一次 widget 的視角
            extracted_settings = self._view_settings_for(self._current_scene_filepath, extracted_settings)
            if extracted_settings:
                self._apply_scene_specific_settings(extracted_settings)
            else:
                self._apply_default_view_settings_to_widgets()
        else:
            self.statusBar.showMessage(f"載入 '{filepath_to_load or '空路徑'}' 失敗。", 5000)
            self._current_scene_filepath = None
            self.table_widget.clear()
            self.table_widget.setRowCount(0); self.table_widget.setColumnCount(1)
            self.table_widget.setHorizontalHeaderLabels(["Command"])
            self._apply_default_view_settings_to_widgets() # 載入失敗也用預設

        # --- 關鍵：在 update_previews 之前，嘗試應用場景特定設定 ---
        # update_previews 內部會調用 _perform_preview_update_logic
        # _perform_preview_update_logic 會從 scene_parser 獲取 Scene 物件
        # 我們需要在 Scene 物件被傳遞給 widget 之前，處理其 embedded_editor_settings_str
        
        # 由於 update_previews 是延遲執行的，我們不能在這裡直接拿到 Scene 物件。
        # _perform_preview_update_logic 才是真正拿到 Scene 物件的地方。
        # 所以，場景特定設定的應用邏輯必須在 _perform_preview_update_logic 內部，
        # 在解析完場景之後，在將 Scene 物件傳遞給預覽窗口之前。
        self.update_previews() 
        self._update_window_title()

        
    def _save_to_filepath(self, filepath_to_save):
        if not filepath_to_save:
            QMessageBox.warning(self, "儲存錯誤", "未指定儲存檔案路徑。")
            return False

        scene_lines = self.table_widget.get_scene_lines()
        
        # 場景檔內嵌的視角原樣保留,不用目前視角覆寫,否則每次存檔都會產生無謂的差異
        embedded_settings_line = None
        if self.table_widget.embedded_settings_str:
            embedded_settings_line = f"#EDITOR_SCENE_SETTINGS_JSON: {self.table_widget.embedded_settings_str}"

        try:
            # 準備要寫入的內容
            lines_to_write = []
            if embedded_settings_line:
                lines_to_write.append(embedded_settings_line)
            
            lines_to_write.extend(scene_lines) # 場景指令

            content_to_write = "\n".join(lines_to_write)
            if content_to_write and not content_to_write.endswith('\n'): # 確保末尾有換行
                content_to_write += '\n'
            elif not content_to_write: # 處理空檔案（只包含設定或完全空）
                content_to_write = '\n' 

            with open(filepath_to_save, 'w', encoding='utf-8') as f:
                f.write(content_to_write)
            
            self.table_widget.mark_saved()
            self._current_scene_filepath = filepath_to_save
            self.table_widget.set_current_filepath(filepath_to_save)
            self._update_window_title()
            self.statusBar.showMessage(f"已儲存 '{os.path.basename(filepath_to_save)}'", 3000)
            
            # >>> 修改：保存全局設定（其中可能包含更新的 last_scene_file） <<<
            self._remember_current_view()
            self._save_settings() 
            # >>> 結束修改 <<<
            return True
        except Exception as e:
            QMessageBox.critical(self, "儲存錯誤", f"無法儲存檔案 '{filepath_to_save}':\n{e}")
            self.statusBar.showMessage(f"儲存 '{os.path.basename(filepath_to_save)}' 失敗。", 5000)
            return False

    def save_current_scene_file(self):
        """Saves the scene to the current filepath, or prompts for Save As if no path."""
        if self._current_scene_filepath:
            return self._save_to_filepath(self._current_scene_filepath)
        else:
            return self.save_scene_file_as_dialog()

    def save_scene_file_as_dialog(self):
        """Opens a Save As dialog and saves the scene to the chosen file."""
        initial_dir = os.getcwd()
        if self._current_scene_filepath:
            initial_dir = os.path.dirname(self._current_scene_filepath)
        
        # 使用 QStandardPaths 獲取推薦的初始目錄，例如文件目錄
        # default_dir = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        # initial_path = os.path.join(default_dir, os.path.basename(self._current_scene_filepath or "untitled.txt"))

        filePath, _ = QFileDialog.getSaveFileName(
            self,
            "Save Scene As",
            self._current_scene_filepath or os.path.join(initial_dir, "untitled.txt"), # Start in current dir or last file's dir
            "Text Files (*.txt);;All Files (*)"
        )
        if filePath:
            return self._save_to_filepath(filePath)
        return False # Dialog cancelled

    def open_scene_file_dialog(self):
        """Opens a file dialog to choose a scene file to load."""
        if self.table_widget.is_modified():
            # >>> 新增：在放棄更改前，詢問是否保存當前場景的特定設定 <<<
            # 這裡的邏輯是，如果放棄更改，那麼當前 widget 中的視角設定也應該被放棄，
            # 或者說，如果用戶選擇不保存場景內容，通常也不會期望單獨保存其視角。
            # 因此，在 Discard 時，我們不需要特意去保存當前場景的特定設定。
            # 它會在下次打開這個（未保存更改的）場景時，讀取檔案中已有的設定。
            # >>> 結束新增思考 <<<
            reply = QMessageBox.question(self, '開啟檔案',
                                         "放棄目前變更並開啟新檔案？",
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.No:
                return

        initial_dir = os.getcwd()
        if self._current_scene_filepath:
            initial_dir = os.path.dirname(self._current_scene_filepath)

        filePath, _ = QFileDialog.getOpenFileName(
            self,
            "Open Scene File",
            initial_dir, # Start in current dir or last file's dir
            "Text Files (*.txt);;All Files (*)"
        )
        if filePath:
            # >>> 修改：打開新檔案時，強制下次預覽更新時重載紋理 <<<
            self._force_texture_reload_on_next_preview_update = True
            # >>> 結束修改 <<<
            self._remember_current_view() # 切換前記下原場景的視角
            # >>> 修改：接收 load_scene_file 返回的設定字串 <<<
            success, extracted_settings = self.table_widget.load_scene_file(filePath)
#             self._current_scene_specific_settings_str = extracted_settings if success else None
            # >>> 結束修改 <<<
            
            if success:
                self._current_scene_filepath = filePath
                self.table_widget.set_current_filepath(filePath)
                self._update_window_title()
                self.update_previews() # _perform_preview_update_logic 會用新的 settings_str
                self.statusBar.showMessage(f"已開啟 '{os.path.basename(filePath)}'", 3000)
                self._save_settings() # 保存全局設定（更新 last_scene_file）
                # 關鍵：根據提取的設定或全局預設，初始化/重置一次 widget 的視角
                extracted_settings = self._view_settings_for(filePath, extracted_settings)
                if extracted_settings:
                    self._apply_scene_specific_settings(extracted_settings)
                else:
                    self._apply_default_view_settings_to_widgets()

                self.update_previews()
                self._save_settings() # 保存全局設定（更新 last_scene_file）
            else:
                QMessageBox.critical(self, "開啟錯誤", f"無法載入檔案 '{filePath}'。")
                self._update_window_title()
                self._apply_default_view_settings_to_widgets()


    def update_previews(self): # 這是新的 update_previews，作為槽函數
        """
        Schedules the actual preview update logic to run in the next event loop iteration.
        This helps ensure that any pending Qt item model updates are completed before
        reading data from the table.
        """
#         print("DEBUG: SceneEditorWindow.update_previews() CALLED, scheduling _perform_preview_update_logic.")
        if self._preview_update_pending:
            return  # 已排定的那一次會讀到最新的表格內容
        self._preview_update_pending = True
        QTimer.singleShot(0, self._perform_preview_update_logic) # 延遲 0ms 執行
        
    # (scene 屬性, 著色器屬性, 建立函數, 單一物件清理函數)
    _OBJECT_BUFFER_SPECS = [
        ('cylinders', '_cylinder_shader_program_id', 'create_cylinder_buffers', 'cleanup_cylinder_buffers_for_entry'),
        ('spheres', '_cylinder_shader_program_id', 'create_sphere_buffers', 'cleanup_sphere_buffers_for_entry'),
        ('buildings', '_building_shader_program_id', 'create_building_buffers', 'cleanup_building_buffers_for_entry'),
        ('trees', '_tree_shader_program_id', 'create_tree_buffers', 'cleanup_tree_buffers_for_entry'),
        ('hills', '_hill_shader_program_id', 'create_hill_buffers', 'cleanup_hill_buffers_for_entry'),
    ]

    def _reuse_or_create_object_buffers(self, scene):
        """
        為場景物件準備 VBO/VAO。參數與上次完全相同的物件直接沿用緩衝區，
        只替新增或改過的物件建立，並刪除不再使用的。須在 OpenGL 上下文中呼叫。
        已合併成批次的類別不會逐物件繪製，因此不建立；須先呼叫 renderer.create_static_batches。
        """
        for attr, shader_attr, create_name, cleanup_name in self._OBJECT_BUFFER_SPECS:
            if not getattr(renderer, shader_attr):
                continue
            create, cleanup = getattr(renderer, create_name), getattr(renderer, cleanup_name)
            previous = self._object_buffer_pool.get(attr, {})
            current = self._object_buffer_pool[attr] = {}
            entries = []
            batched = attr in scene.static_batches
            for line_id, data in (() if batched else getattr(scene, attr)):
                same = previous.get(data)
                if same:
                    ready, success = same.pop(), True
                else:
                    ready, success = create((line_id, data))
                if success:
                    current.setdefault(data, []).append(ready)
                entries.append((line_id, ready if success else data))
            if not batched:
                setattr(scene, attr, entries)
            for unused in previous.values():
                for data in unused:
                    cleanup((None, data))

    def _sound_system(self):
        """第一次用到聲音時才建立。"""
        if self.preview_widget.sound_system is None:
            self.preview_widget.sound_system = SoundSystem(vehicle=False, enabled=False)
        return self.preview_widget.sound_system

    def _on_sound_toggled(self, checked):
        sounds = self._sound_system()
        sounds.set_enabled(checked)
        sounds.set_scene(self.preview_widget._scene_data)
        count = len(self.preview_widget._scene_data.sounds) if self.preview_widget._scene_data else 0
        self.statusBar.showMessage(f"場景聲音已開啟,共 {count} 個音源。" if checked else "場景聲音已關閉。", 3000)

    def audition_selected_sound(self):
        row = self.table_widget.currentRow()
        lines = self.table_widget.get_scene_lines()
        parts = lines[row].split() if 0 <= row < len(lines) else []
        if len(parts) < 2 or parts[0].lower() not in ("sound", "turnoutsound", "vehiclesound"):
            self.statusBar.showMessage("請先選取一行 sound、turnoutsound 或 vehiclesound 指令。", 3000)
            return
        filename = parts[2] if parts[0].lower() == "vehiclesound" and len(parts) > 2 else parts[1]
        played = self._sound_system().audition(filename)
        self.statusBar.showMessage(f"試聽 {filename}" if played else f"無法播放 {filename},請確認檔案在 sounds 資料夾。", 4000)

    def _perform_preview_update_logic(self):
        self._preview_update_pending = False
        # print("Updating editor previews...") #減少訊息

        current_table_lines = self.table_widget.get_scene_lines()
        
        base_directory_for_imports = os.getcwd()
        current_filename_for_display = "Untitled"
        
        
        if self._current_scene_filepath and os.path.exists(self._current_scene_filepath):
            base_directory_for_imports = os.path.dirname(self._current_scene_filepath)
            current_filename_for_display = os.path.basename(self._current_scene_filepath)
        elif self.table_widget.get_current_filepath():
            temp_path = self.table_widget.get_current_filepath()
            base_directory_for_imports = os.path.dirname(temp_path)
            current_filename_for_display = os.path.basename(temp_path)


        # --- START OF MODIFICATION: Context management now covers parsing and resource creation ---
        self.preview_widget.makeCurrent() # << --- 獲取上下文
        try:
            # >>> 修改：根據標記決定是否清除紋理快取 <<<
            if self._force_texture_reload_on_next_preview_update:
                print("編輯器預覽更新：檢測到需要強制重載紋理，正在清除快取...") # Debug
                if texture_loader:
                    texture_loader.clear_texture_cache()
                if hasattr(renderer, 'skybox_texture_cache'):
                    for tex_id in renderer.skybox_texture_cache.values():
                        try:
                            if glIsTexture(tex_id): glDeleteTextures(1, [tex_id])
                        except Exception as cleanup_error:
                            print(f"警告 (編輯器預覽更新): 清理天空盒紋理 {tex_id} 時出錯: {cleanup_error}")
                    renderer.skybox_texture_cache.clear()
                self._force_texture_reload_on_next_preview_update = False # 重置標記
            # else:
                # print("編輯器預覽更新：未檢測到強制重載紋理標記，保留現有快取。") # Debug
            # >>> 結束修改 <<<

            if scene_parser.texture_loader is None:
                scene_parser.set_texture_loader(texture_loader)

            # --- 1. 解析場景數據，這會填充 parsed_scene.embedded_editor_settings_str ---
            parsed_scene = scene_parser.parse_scene_from_lines(
                current_table_lines, 
                base_directory_for_imports,
                current_filename_for_display,
                initial_scene=None, 
                load_textures=True # 紋理載入會發生在這裡
            )
            # >>> 新增：如果 parsed_scene 成功創建，將我們之前提取的設定字串賦值給它 <<<
            # 這樣，如果 scene_parser 內部或 Scene 物件將來需要訪問這個原始的內嵌字串，它仍然可用。
            # 但對於視角設定，我們主要使用 self._current_scene_specific_settings_str。
            if parsed_scene:
                parsed_scene.embedded_editor_settings_str = self._current_scene_specific_settings_str
            # >>> 結束新增 <<<

            # --- 2. 舊的預覽資源 ---
            # 沒有改變的軌道與批次由第 3 步接手，其餘在那之後釋放
            old_scene = self.preview_widget._scene_data
            old_track = old_scene.track if old_scene else None
            # 物件緩衝區不在這裡清理：第 3 步會沿用沒有改變的，其餘才刪除

            # --- 3. 為新解析的 parsed_scene 創建資源 ---
            if parsed_scene:
                # ... (為軌道、山丘、建築物等創建 VBO/VAO 的程式碼) ...
                if parsed_scene.track:
                    try:
                        parsed_scene.track.create_all_segment_buffers(previous=old_track)
                    except Exception as e_track_buf:
                        print(f"  Error creating track buffers for preview in _perform_preview_update_logic: {e_track_buf}")
                renderer.create_static_batches(parsed_scene, self._world_vertex_cache,
                                               needs_own_buffers=False, previous=old_scene)
                self._reuse_or_create_object_buffers(parsed_scene)
            if old_scene:
                renderer.cleanup_static_batches(old_scene)
                if old_track:
                    old_track.clear()

        finally:
            self.preview_widget.doneCurrent() # << --- 在所有GL相關操作完成後才釋放上下文
        # --- END OF MODIFICATION: Context management ---

        # --- 4. 應用場景特定設定 (如果存在) ---
#         self._apply_scene_specific_settings(self._current_scene_specific_settings_str)
        # --- 結束應用設定 ---


        # --- 5. 決定背景信息 (非GL操作) ---
        background_info_for_preview = None 
        current_row_in_table = self.table_widget.currentRow()
        if parsed_scene:
            background_info_for_preview = parsed_scene.initial_background_info
            if current_row_in_table >= 0 and current_row_in_table < len(current_table_lines):
                # ... (向上查找背景指令的邏輯不變) ...
                last_bg_info_found_upwards = None
                for i in range(current_row_in_table, -1, -1):
                    line_text = current_table_lines[i].strip()
                    if line_text and not line_text.startswith('#'):
                        parts = line_text.split()
                        cmd = parts[0].lower() if parts else ""
                        if cmd == "skybox" and len(parts) > 1:
                            last_bg_info_found_upwards = {'type': 'skybox', 'base_name': parts[1]}
                            break 
                        elif cmd == "skydome" and len(parts) > 1:
                            skydome_file = parts[1]
                            skydome_tex_id = None
                            if parsed_scene.initial_background_info and \
                               parsed_scene.initial_background_info.get('type') == 'skydome' and \
                               parsed_scene.initial_background_info.get('file') == skydome_file:
                                skydome_tex_id = parsed_scene.initial_background_info.get('id')
                            if skydome_tex_id is None and parsed_scene.background_triggers:
                                for _, bg_info_dict in parsed_scene.background_triggers:
                                    if bg_info_dict.get('type') == 'skydome' and bg_info_dict.get('file') == skydome_file:
                                        skydome_tex_id = bg_info_dict.get('id')
                                        if skydome_tex_id: break
                            if skydome_tex_id is None and texture_loader:
                                tex_info_skydome = texture_loader.load_texture(skydome_file) # load_texture返回字典
                                if tex_info_skydome: skydome_tex_id = tex_info_skydome.get('id')
                            last_bg_info_found_upwards = {'type': 'skydome', 'file': skydome_file, 'id': skydome_tex_id}
                            break
                if last_bg_info_found_upwards is not None:
                    background_info_for_preview = last_bg_info_found_upwards

        # --- 6. 更新 widget ---
        try:
            self.minimap_widget.update_scene(parsed_scene) # update_scene 內部只更新數據，不調用GL
        except Exception as e:
            print(f"Error updating minimap widget: {e}")

        # --- 5. 更新3D預覽窗口 (傳遞已處理好資源的 scene 和背景) ---
        try:
            # PreviewGLWidget.update_scene 現在只負責更新其內部數據指針和觸發重繪
            # 它不再負責清理舊資源或創建新資源，這些已在上面完成。
            self.preview_widget.update_scene(parsed_scene, background_info_for_preview)
            if self.preview_widget.sound_system:
                self.preview_widget.sound_system.set_scene(parsed_scene)
        except Exception as e:
            print(f"Error updating 3D preview widget: {e}")
            import traceback
            traceback.print_exc()
        
        # print("編輯器預覽已更新。") #減少訊息


    def ask_reload_current_scene(self):
        """Asks to reload the current scene file from disk."""
        if not self._current_scene_filepath or not os.path.exists(self._current_scene_filepath):
            QMessageBox.information(self, "Reload Scene", "No current file to reload or file does not exist.")
            return

        if self.table_widget.is_modified():
            reply = QMessageBox.question(self, 'Reload Scene',
                                         f"Discard current changes and reload '{os.path.basename(self._current_scene_filepath)}' from disk?",
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.No:
                return
        
        # >>> 修改：重新載入檔案時，強制下次預覽更新時重載紋理 <<<
        self._force_texture_reload_on_next_preview_update = True
        # >>> 結束修改 <<<
        # Proceed with reload for the _current_scene_filepath
        if self.table_widget.load_scene_file(self._current_scene_filepath):
            self._update_window_title()
            self.update_previews()
            self.statusBar.showMessage(f"Reloaded '{os.path.basename(self._current_scene_filepath)}'", 3000)
        else:
            QMessageBox.critical(self, "Reload Error", f"Could not reload file '{self._current_scene_filepath}'.")

    def closeEvent(self, event):
#         settings_saved_on_exit = self._save_settings() 
#         if not settings_saved_on_exit:
#              pass
            
        if self.table_widget.is_modified():
            reply = QMessageBox.question(self, 'Exit Editor',
                                         "You have unsaved changes. Save before exiting?",
                                         QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
                                         QMessageBox.Cancel) 

            if reply == QMessageBox.Save:
                # --- 修改：調用 save_current_scene_file ---
                if not self.save_current_scene_file(): # This handles if _current_scene_filepath is None
                # ----------------------------------------
                    event.ignore() 
                    return
            elif reply == QMessageBox.Discard:
                pass 
            else: 
                event.ignore() 
                return
            # 如果是 Discard，則不保存場景內容，也不保存其特定視角設定。

        # 沒有修改就不寫場景檔;視角只記在本機設定檔
        self._remember_current_view()
        # 2. 然後儲存本機的 editor_settings.local.json
        settings_saved_on_exit = self._save_settings() # 這個現在只保存全局設定
        if not settings_saved_on_exit:
            # 可以選擇是否因為全局設定保存失敗而阻止退出，通常不會。
            pass

        # ... (其餘 cleanup 邏輯保持不變) ...
        if event.isAccepted(): # 確保事件沒有被忽略
            print("Cleaning up editor resources...")
            if self.preview_widget.sound_system:
                self.preview_widget.sound_system.stop()
            if hasattr(self, 'preview_widget') and self.preview_widget._timer.isActive():
                self.preview_widget.makeCurrent() # <--- 獲取GL上下文
                try:
                    if self.preview_widget._timer.isActive():
                        self.preview_widget._timer.stop()
                        print("Stopped preview timer.")
                    ### --- START OF MODIFICATION: Cleanup Hill Buffers from Editor's Scene ---
                    if self.preview_widget._scene_data and \
                       hasattr(self.preview_widget._scene_data, 'hills') and \
                       self.preview_widget._scene_data.hills:
                        if hasattr(renderer, 'cleanup_all_hill_buffers'):
                            print("編輯器關閉前，清理預覽場景的山丘緩衝區...")
                            renderer.cleanup_all_hill_buffers(self.preview_widget._scene_data.hills)
                        if hasattr(renderer, 'cleanup_all_tree_buffers'):
                            print("編輯器關閉前，清理預覽場景的山丘緩衝區...")
                            renderer.cleanup_all_tree_buffers(self.preview_widget._scene_data.trees)
                        if hasattr(renderer, 'cleanup_all_cylinder_buffers'):
                            print("編輯器關閉前，清理預覽場景的山丘緩衝區...")
                            renderer.cleanup_all_cylinder_buffers(self.preview_widget._scene_data.cylinders)
                        if hasattr(renderer, 'cleanup_all_sphere_buffers'):
                            renderer.cleanup_all_sphere_buffers(self.preview_widget._scene_data.spheres)
                        else:
                            print("警告 (編輯器關閉): renderer 模塊中未找到 cleanup_all_hill_buffers。")
                    ### --- END OF MODIFICATION ---

                    last_scene_in_editor = self.preview_widget._scene_data 
                    if last_scene_in_editor:
                        renderer.cleanup_static_batches(last_scene_in_editor)
                        if last_scene_in_editor.track:
                            last_scene_in_editor.track.clear()
                            print("Cleaned up track buffers from editor's last scene.")
                        if hasattr(last_scene_in_editor, 'hills') and last_scene_in_editor.hills and hasattr(renderer, 'cleanup_all_hill_buffers'):
                            renderer.cleanup_all_hill_buffers(last_scene_in_editor.hills)
                        # --- 新增: 清理預覽場景的 Building 緩衝區 ---
                        if hasattr(last_scene_in_editor, 'buildings') and last_scene_in_editor.buildings and hasattr(renderer, 'cleanup_all_building_buffers'):
                            # print("編輯器關閉前，清理預覽場景的 Building 緩衝區...") #減少訊息
                            renderer.cleanup_all_building_buffers(last_scene_in_editor.buildings)
                        # --- 結束新增 ---



                    if texture_loader:
                        texture_loader.clear_texture_cache()
                    if hasattr(renderer, 'skybox_texture_cache'):
                         for tex_id in renderer.skybox_texture_cache.values():
                             try:
                                if glIsTexture(tex_id): glDeleteTextures(1, [tex_id])
                             except Exception as cleanup_error: print(f"Warn: Error cleaning up skybox texture {tex_id}: {cleanup_error}")
                         renderer.skybox_texture_cache.clear()
                         print("Skybox texture cache cleared.")

                    # Hill shader cleanup
                    if hasattr(renderer, '_hill_shader_program_id') and renderer._hill_shader_program_id is not None:
                        try:
                            glDeleteProgram(renderer._hill_shader_program_id)
                            renderer._hill_shader_program_id = None
                        except Exception as e_shader_del_editor: pass #忽略錯誤
                    # Building shader cleanup
                    if hasattr(renderer, '_building_shader_program_id') and renderer._building_shader_program_id is not None:
                        try:
                            glDeleteProgram(renderer._building_shader_program_id)
                            renderer._building_shader_program_id = None
                        except Exception as e_shader_del_editor: pass #忽略錯誤
                        
                    minimap_renderer.cleanup_minimap_renderer()

                finally:
                    self.preview_widget.doneCurrent() # <--- 釋放GL上下文


            if pygame.font.get_init():
                pygame.font.quit()
            print("Editor cleanup complete.")
            event.accept()

    def _on_table_selection_changed(self, current_row, current_column, previous_row, previous_column):
        # --- 高亮邏輯 ---
        if current_row >= 0:
            # 當選中有效行時，設置高亮目標為當前物理行號 (表格行索引+1)
            # 使用集合形式以保持擴展性
            self.minimap_widget.set_highlight_targets({current_row + 1})
        else:
            # 如果沒有選中任何行 (例如表格清空後)
            self.minimap_widget.clear_highlight_targets()
        
        # --- START OF MODIFICATION: Use self.table_widget._command_hints ---
        # This ensures we are using the same hint source as the table widget itself if it's directly populated.
        # Or, if the table widget gets hints from scene_parser, then scene_parser.COMMAND_HINTS is fine.
        # For consistency, let's assume the table_widget holds the definitive list it uses.
        # command_hints_source = self.table_widget._command_hints # Accessing "private" member, better if there's a getter
        command_hints_source = scene_parser.COMMAND_HINTS # Assuming this is the canonical source
        # --- END OF MODIFICATION ---

        # --- 更新參數提示 (這部分邏輯從 SceneTableWidget 移過來或保持獨立) ---
        # 建議將參數提示的更新邏輯也放在這裡，與高亮同步觸發
        if current_row >= 0:
            command_item = self.table_widget.item(current_row, 0)
            command = command_item.text().lower().strip() if command_item else ""
            hints = command_hints_source.get(command, []) 
            max_cols = self.table_widget.columnCount() # Use current table column count
            
            # Determine how many headers to generate based on hints or existing columns
            num_headers_needed = max(len(hints), max_cols if max_cols > 0 else 1)
            if command and not hints and max_cols > 0: # Command typed, but no hints, use Px for all
                num_headers_needed = max_cols
            elif not command and max_cols > 0: # Empty row, use Px
                 num_headers_needed = max_cols


            new_headers = []
            if not command and current_row >=0: # Empty or invalid command line
                new_headers = ["Command"] + [f"P{i}" for i in range(1, num_headers_needed if num_headers_needed >0 else 1)]
            elif not hints: # Command has no hints defined
                 new_headers = ["Command"] + [f"P{i}" for i in range(1, num_headers_needed if num_headers_needed >0 else 1)]
            else: # Command has hints
                 new_headers = [hints[i] if i < len(hints) else f"P{i}" for i in range(num_headers_needed)]

            current_actual_headers = []
            for c_idx in range(self.table_widget.columnCount()):
                header_item = self.table_widget.horizontalHeaderItem(c_idx)
                current_actual_headers.append(header_item.text() if header_item else "")
            
            # Only update if headers are different to prevent unnecessary resizing/flicker
            if new_headers != current_actual_headers:
                 # --- MODIFICATION: Ensure table has enough columns for all hints ---
                 if len(new_headers) > self.table_widget.columnCount():
                     self.table_widget.setColumnCount(len(new_headers))
                 # --- END OF MODIFICATION ---
                 self.table_widget.setHorizontalHeaderLabels(new_headers)
                 self.table_widget._resize_columns_to_header_labels() 
        else: # No row selected
            default_cols = self.table_widget.columnCount() if self.table_widget.columnCount() > 0 else 1
            self.table_widget.setHorizontalHeaderLabels(["Command"] + [f"P{i+1}" for i in range(default_cols -1)])
            self.table_widget._resize_columns_to_header_labels()
    
# --- Main Application Execution ---
if __name__ == '__main__':
    try:
        # Set working directory to script's location
        os.chdir(os.path.dirname(os.path.abspath(__file__)))
        print(f"工作目錄設定為: {os.getcwd()}")
    except Exception as e:
        print(f"無法更改工作目錄: {e}")

    # Ensure Pygame display is initialized *before* QGLWidget instances are created
    # This can sometimes help with OpenGL context sharing issues, although not guaranteed.
    # try:
    #     pygame.init()
    #     pygame.display.set_mode((1, 1), pygame.OPENGL) # Minimal Pygame GL context
    # except pygame.error as e:
    #     print(f"Warning: Minimal Pygame init failed: {e}")


    app = QApplication(sys.argv)
    editor = SceneEditorWindow()
    editor.show()
    exit_code = app.exec_()

    # Optional: Final pygame quit after Qt loop finishes
    # --- 修改：只退出已初始化的部分 ---
    if pygame.get_init():
        pygame.quit()
    if pygame.font.get_init():
        pygame.font.quit()
    # ----------------------------------

    sys.exit(exit_code)
