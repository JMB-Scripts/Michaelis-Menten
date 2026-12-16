# =============================================================================
# MM-Fit: An Enzyme Kinetics Analysis Application 
# Version: 6.8 (Settings window: units, colors with history, cone width, red circles)
# =============================================================================

import os
import sys
import io
import random
import re
import shutil
import filecmp

VERSION = "6.8"

# --- Matplotlib font cache ---
def set_mpl_cache_dir():
    """Gives matplotlib a writable folder that already contains its list of fonts.

    If the folder is not writable, matplotlib scans all the fonts again at each start (about 20 s).
    """
    home = os.path.expanduser("~")
    if sys.platform.startswith('win'):
        base_dir = os.getenv('LOCALAPPDATA') or os.path.join(home, 'AppData', 'Local')
    elif sys.platform == 'darwin':
        base_dir = os.path.join(home, 'Library', 'Application Support')
    else:
        base_dir = os.path.join(home, '.config')

    # The application has its own list, limited to the fonts of matplotlib (see MM-Fit.spec)
    bundled = os.path.join(getattr(sys, '_MEIPASS', ''), 'mpl_cache')
    frozen = getattr(sys, 'frozen', False) and os.path.isdir(bundled)
    cache_dir = os.path.join(base_dir, 'MM-Fit', 'mpl_cache_app' if frozen else 'mpl_cache')

    try:
        os.makedirs(cache_dir, exist_ok=True)
        if frozen:
            for name in os.listdir(bundled):
                source, target = os.path.join(bundled, name), os.path.join(cache_dir, name)
                if not (os.path.exists(target) and filecmp.cmp(source, target, shallow=False)):
                    shutil.copyfile(source, target)
        os.environ['MPLCONFIGDIR'] = cache_dir
    except OSError as e:
        print(f"Warning: Could not set custom Matplotlib cache: {e}")
        if frozen:
            os.environ['MPLCONFIGDIR'] = bundled

# Run this BEFORE importing matplotlib
set_mpl_cache_dir()

# --- Library Imports ---
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QLabel, QPushButton, QTableWidget, QTableWidgetItem, QDialog,
                             QFileDialog, QMessageBox, QAbstractItemView, QGridLayout,
                             QCheckBox, QHeaderView, QScrollArea, QLineEdit, QSplashScreen,
                             QDoubleSpinBox, QSlider, QGroupBox)
from PyQt5.QtCore import Qt, QRectF, QTimer, QByteArray, QPointF, QPoint
from PyQt5.QtGui import (QPainter, QPixmap, QPen, QFont, QBrush, QFontMetrics, QImage, QColor, QPolygonF, QPainterPath)
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from matplotlib.ticker import FormatStrFormatter, ScalarFormatter
import numpy as np
from scipy.optimize import curve_fit
from scipy.stats import linregress
from PyQt5.QtPrintSupport import QPrinter, QPrintDialog
try:
    from PyQt5.QtSvg import QSvgRenderer      # Vector rendering of the report graph
except ImportError:                           # Automatically fall back to a high-resolution PNG
    QSvgRenderer = None

# --- Printed report settings (adjustable here) -------------------------------
REPORT_MARGIN_MM = 5                 # Inner margin in addition to the printable area
REPORT_GAP_MM = 6                    # Gap between the graph and the table
REPORT_TABLE_MAX_FRACTION = 0.35     # Maximum fraction of the page used by the table
REPORT_TABLE_FONT_PT = (9, 8.5, 8)   # Font sizes tried in order (last size is the minimum)
REPORT_TABLE_UNIT_MIN_PT = 8         # Minimum font size for the units row
REPORT_GRAPH_LEGEND_PT = 9           # Graph legend font size on paper
REPORT_GRAPH_RC = {                  # Physical font sizes on paper (figure is rendered at 1:1 scale)
    'font.size': 10, 'axes.titlesize': 13, 'axes.labelsize': 11,
    'xtick.labelsize': 10, 'ytick.labelsize': 10,
}

class SettingsDialog(QDialog):
    """Settings window: axis units, series colors, residual cone and outlier circles.

    Colors are applied to the plot as soon as they change (to try them); the other settings
    when "Apply" is clicked. "Cancel" brings back the colors that were used when the window opened."""

    MAX_SWATCHES = 10

    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self._start_color_pos = main.color_pos
        self.setWindowTitle("Settings")
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)

        # --- Units ---
        units_box = QGroupBox("Units")
        units_layout = QVBoxLayout(units_box)
        info = QLabel("Tip: use '_' for subscripts and '^' for superscripts. "
                      "For example, µmol.L^-1.s^-1 will render as µmol.L⁻¹.s⁻¹.")
        info.setWordWrap(True)
        info.setStyleSheet("color: #666; font-size: 11px;")
        units_layout.addWidget(info)
        grid = QGridLayout()
        grid.addWidget(QLabel("X axis unit ([S]0):"), 0, 0)
        self.x_input = QLineEdit(main.x_unit)
        self.x_input.setPlaceholderText("e.g. µM")
        grid.addWidget(self.x_input, 0, 1)
        grid.addWidget(QLabel("Y axis unit (v0):"), 1, 0)
        self.y_input = QLineEdit(main.y_unit)
        self.y_input.setPlaceholderText("e.g. µmol.min^-1")
        grid.addWidget(self.y_input, 1, 1)
        units_layout.addLayout(grid)
        layout.addWidget(units_box)

        # --- Colors ---
        colors_box = QGroupBox("Series colors")
        colors_layout = QVBoxLayout(colors_box)
        self.swatch_layout = QHBoxLayout()
        self.swatch_layout.setSpacing(4)
        self.swatches = []
        for _ in range(self._n_swatches()):
            sw = QLabel()
            sw.setFixedSize(26, 18)
            self.swatches.append(sw)
            self.swatch_layout.addWidget(sw)
        self.swatch_layout.addStretch()
        self.palette_label = QLabel()
        self.palette_label.setStyleSheet("color: #666;")
        self.swatch_layout.addWidget(self.palette_label)
        colors_layout.addLayout(self.swatch_layout)

        nav = QHBoxLayout()
        self.prev_button = QPushButton("◀ Previous")
        self.random_button = QPushButton("🎲 Random colors")
        self.next_button = QPushButton("Next ▶")
        for b in (self.prev_button, self.random_button, self.next_button):
            b.setStyleSheet(MainWindow.STYLE_SECONDARY)
            nav.addWidget(b)
        self.prev_button.clicked.connect(lambda: self._change_colors(main.previous_colors))
        self.random_button.clicked.connect(lambda: self._change_colors(main.random_colors))
        self.next_button.clicked.connect(lambda: self._change_colors(main.next_colors))
        colors_layout.addLayout(nav)
        hint = QLabel("Colors are applied to the plot right away: try them, then go back with ◀ Previous.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #666; font-size: 11px;")
        colors_layout.addWidget(hint)
        layout.addWidget(colors_box)

        # --- Residuals ---
        res_box = QGroupBox("Residuals")
        res_layout = QVBoxLayout(res_box)
        cone_row = QHBoxLayout()
        cone_row.addWidget(QLabel("Cone width: ± "))
        self.cone_input = QDoubleSpinBox()
        self.cone_input.setRange(0.5, 100.0)
        self.cone_input.setDecimals(1)
        self.cone_input.setSingleStep(1.0)
        self.cone_input.setSuffix(" %")
        self.cone_input.setValue(main.cone_pct)
        cone_row.addWidget(self.cone_input)
        cone_row.addWidget(QLabel("of the fitted value (default 10 %)"))
        cone_row.addStretch()
        res_layout.addLayout(cone_row)
        self.circles_checkbox = QCheckBox("Circle in red the points outside the cone (outliers)")
        self.circles_checkbox.setChecked(main.show_outlier_circles)
        res_layout.addWidget(self.circles_checkbox)
        note = QLabel("Outliers stay in red in the printed table and in 'Exclude data', "
                      "even when the circles are hidden.")
        note.setWordWrap(True)
        note.setStyleSheet("color: #666; font-size: 11px;")
        res_layout.addWidget(note)
        layout.addWidget(res_box)

        # --- Buttons ---
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel = QPushButton("Cancel")
        cancel.setStyleSheet(MainWindow.STYLE_SECONDARY)
        cancel.clicked.connect(self.reject)
        apply_button = QPushButton("Apply")
        apply_button.setStyleSheet(MainWindow.STYLE_ACTION)
        apply_button.setDefault(True)
        apply_button.clicked.connect(self.accept)
        btn_layout.addWidget(cancel)
        btn_layout.addWidget(apply_button)
        layout.addLayout(btn_layout)

        self._update_colors()

    def _n_swatches(self):
        n_series = self.main.data_table.columnCount() - 2
        return max(1, min(self.MAX_SWATCHES, n_series if n_series > 0 else 6))

    def _change_colors(self, action):
        action()
        self._update_colors()
        self.main.refresh_plots()

    def _update_colors(self):
        from matplotlib.colors import to_hex
        colors = self.main.series_colors
        for i, sw in enumerate(self.swatches):
            sw.setStyleSheet(f"background-color: {to_hex(colors[i % len(colors)])};"
                             "border: 1px solid #555; border-radius: 3px;")
        n = len(self.main.color_history)
        self.palette_label.setText(f"Colors {self.main.color_pos + 1} / {n}")
        self.prev_button.setEnabled(self.main.color_pos > 0)
        self.next_button.setEnabled(self.main.color_pos < n - 1)

    def accept(self):
        m = self.main
        m.x_unit = self.x_input.text().strip()
        m.y_unit = self.y_input.text().strip()
        m.cone_pct = self.cone_input.value()
        m.show_outlier_circles = self.circles_checkbox.isChecked()
        super().accept()
        m.refresh_plots()

    def reject(self):
        # Cancel: back to the colors used when the window was opened
        if self.main.color_pos != self._start_color_pos:
            self.main.set_color_pos(self._start_color_pos)
            self.main.refresh_plots()
        super().reject()


class PedagogicalSimulation(QMainWindow):
    """How-To-Fit: Interactive window explaining the regression process."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("MM-Fit - How-To-Fit")
        self.resize(1150, 750)
        
        self.num_frames = 120 
        self.current_frame = 0
        
        self.vmax_true = 100.0
        self.km_true = 5.0
        self.s_data = np.linspace(0, 25, 15)
        
        self._generate_base_data()
        self._setup_ui()
        self.generate_trajectory()
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.next_frame)
        self.timer.setInterval(60) 
        self.update_plot()

    def _generate_base_data(self):
        np.random.seed(42)
        def mm_eq(s, vmax, km): return (vmax * s) / (km + s)
            
        self.v_data = mm_eq(self.s_data, self.vmax_true, self.km_true) + np.random.normal(0, 4, len(self.s_data))
        self.v_data = np.maximum(self.v_data, 0.5)
        
        popt, _ = curve_fit(mm_eq, self.s_data, self.v_data, p0=[120, 10])
        self.vmax_opt, self.km_opt = popt
        
        self.target_idx = 7 
        self.target_s = self.s_data[self.target_idx]
        self.target_v_exp = self.v_data[self.target_idx]

    def generate_trajectory(self):
        vmax_start = self.spin_vmax.value()
        km_start = self.spin_km.value()
        
        t = np.linspace(0, 5, self.num_frames - 10)
        approche = np.exp(-t)
        vmax_base = self.vmax_opt + (vmax_start - self.vmax_opt) * approche
        km_base = self.km_opt + (km_start - self.km_opt) * approche
        
        dir_vmax = 1 if self.vmax_opt > vmax_start else -1
        dir_km = 1 if self.km_opt > km_start else -1
        
        vmax_over_target = self.vmax_opt + dir_vmax * (self.vmax_opt * 0.08)
        km_over_target = self.km_opt + dir_km * (self.km_opt * 0.15)
        
        vmax_over = np.linspace(vmax_base[-1], vmax_over_target, 5) 
        km_over = np.linspace(km_base[-1], km_over_target, 5)
        
        vmax_end = np.full(5, self.vmax_opt)
        km_end = np.full(5, self.km_opt)
        
        self.vmax_traj = np.concatenate([vmax_base, vmax_over, vmax_end])
        self.km_traj = np.concatenate([km_base, km_over, km_end])

        self.ssr_traj = np.array([
            np.sum((self.v_data - (v * self.s_data) / (k + self.s_data))**2)
            for v, k in zip(self.vmax_traj, self.km_traj)
        ])
        
        self.current_frame = 0
        if hasattr(self, 'slider'):
            self.slider.setValue(0)
        self.update_plot()

    def _setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        
        top_bar_layout = QHBoxLayout()
        
        top_bar_layout.addWidget(QLabel("Initial Vmax:"))
        self.spin_vmax = QDoubleSpinBox()
        self.spin_vmax.setRange(0, 300)
        self.spin_vmax.setValue(30.0) 
        top_bar_layout.addWidget(self.spin_vmax)
        
        top_bar_layout.addSpacing(20)
        
        top_bar_layout.addWidget(QLabel("Initial Km:"))
        self.spin_km = QDoubleSpinBox()
        self.spin_km.setRange(0.1, 50)
        self.spin_km.setValue(15.0) 
        top_bar_layout.addWidget(self.spin_km)
        
        top_bar_layout.addSpacing(20)
        
        btn_recalc = QPushButton("🔄 Calculate Trajectory")
        btn_recalc.setStyleSheet("font-weight: bold; background-color: #e0f7fa;")
        btn_recalc.clicked.connect(self.generate_trajectory)
        top_bar_layout.addWidget(btn_recalc)
        
        top_bar_layout.addStretch() 
        layout.addLayout(top_bar_layout)
        
        self.figure = Figure(figsize=(11, 6), dpi=100, constrained_layout=True)
        self.canvas = FigureCanvas(self.figure)
        layout.addWidget(self.canvas)
        
        gs = self.figure.add_gridspec(3, 2, width_ratios=[1.3, 1], hspace=0.05)
        
        self.ax1 = self.figure.add_subplot(gs[:, 0])
        self.ax1.scatter(self.s_data, self.v_data, color='black', label='Experimental Data', zorder=5)
        self.s_plot = np.linspace(0, max(self.s_data) * 1.1, 100)
        self.line_mm, = self.ax1.plot([], [], 'b-', linewidth=2, label='Fitted Curve', zorder=4)
        
        self.line_residu, = self.ax1.plot([], [], 'r--', linewidth=2, label='Residual', zorder=3)
        self.ax1.plot(self.target_s, self.target_v_exp, 'ro', markersize=8, zorder=6)
        
        self.ax1.set_title("1. Global Error Minimization")
        self.ax1.set_xlim(0, max(self.s_data) * 1.1)
        self.ax1.set_ylim(0, max(self.v_data) * 1.4) 
        self.ax1.set_xlabel(MainWindow.format_units("[S]_0"))
        self.ax1.set_ylabel(MainWindow.format_units("v_0"))
        self.ax1.legend(loc='upper left')
        
        self.text_global = self.ax1.text(0.97, 0.97, "", transform=self.ax1.transAxes, 
                                      fontsize=10, verticalalignment='top', horizontalalignment='right',
                                      bbox=dict(facecolor='white', alpha=0.9))
        
        self.text_detail = self.ax1.text(0.35, 0.05, "", transform=self.ax1.transAxes, 
                                      fontsize=10, bbox=dict(facecolor='#ffcccc', edgecolor='red', alpha=0.7))

        self.ax_vmax = self.figure.add_subplot(gs[0, 1])
        self.line_traj_vmax, = self.ax_vmax.plot([], [], 'g-', label='Vmax', linewidth=2)
        self.pt_vmax, = self.ax_vmax.plot([], [], 'go', markersize=6)
        self.line_opt_vmax = self.ax_vmax.axhline(self.vmax_opt, color='green', linestyle=':', alpha=0.5)
        self.ax_vmax.set_title("2. Vmax Convergence")
        self.ax_vmax.set_ylabel("Vmax")
        self.ax_vmax.set_xlim(0, self.num_frames)
        self.ax_vmax.grid(True, linestyle=':', alpha=0.6)
        self.ax_vmax.tick_params(labelbottom=False)
        
        self.ax_km = self.figure.add_subplot(gs[1, 1], sharex=self.ax_vmax)
        self.line_traj_km, = self.ax_km.plot([], [], 'm-', label='Km', linewidth=2)
        self.pt_km, = self.ax_km.plot([], [], 'mo', markersize=6)
        self.line_opt_km = self.ax_km.axhline(self.km_opt, color='magenta', linestyle=':', alpha=0.5)
        self.ax_km.set_title("3. Km Convergence")
        self.ax_km.set_ylabel("Km")
        self.ax_km.grid(True, linestyle=':', alpha=0.6)
        self.ax_km.tick_params(labelbottom=False)

        self.ax_ssr = self.figure.add_subplot(gs[2, 1], sharex=self.ax_vmax)
        self.line_traj_ssr, = self.ax_ssr.plot([], [], '-', color='#ff7f0e', label='Σ Squared Error', linewidth=2)
        self.pt_ssr, = self.ax_ssr.plot([], [], 'o', color='#ff7f0e', markersize=6)
        
        opt_v = (self.vmax_opt * self.s_data) / (self.km_opt + self.s_data)
        self.ssr_opt = np.sum((self.v_data - opt_v)**2)
        self.line_opt_ssr = self.ax_ssr.axhline(self.ssr_opt, color='#ff7f0e', linestyle=':', alpha=0.5)
        
        self.ax_ssr.set_title("4. Σ Squared Error Convergence")
        self.ax_ssr.set_xlabel("Algorithm Step")
        self.ax_ssr.set_ylabel("Σ Squared Error")
        self.ax_ssr.grid(True, linestyle=':', alpha=0.6)
        
        control_layout = QHBoxLayout()
        self.btn_prev = QPushButton("⏪ Step")
        self.btn_prev.clicked.connect(self.step_backward)
        self.btn_play = QPushButton("▶ Play")
        self.btn_play.clicked.connect(self.toggle_play)
        self.btn_next = QPushButton("Step ⏩")
        self.btn_next.clicked.connect(self.step_forward)
        
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setMinimum(0)
        self.slider.setMaximum(self.num_frames - 1)
        self.slider.setTickPosition(QSlider.TicksBelow)
        self.slider.setTickInterval(10)
        self.slider.valueChanged.connect(self.on_slider_change)
        
        self.btn_save = QPushButton("💾 Save GIF")
        self.btn_save.clicked.connect(self.save_gif)
        
        control_layout.addWidget(self.btn_prev)
        control_layout.addWidget(self.btn_play)
        control_layout.addWidget(self.btn_next)
        control_layout.addWidget(self.slider)
        control_layout.addWidget(self.btn_save)
        layout.addLayout(control_layout)

    def toggle_play(self):
        if self.timer.isActive():
            self.timer.stop()
            self.btn_play.setText("▶ Play")
        else:
            if self.current_frame >= self.num_frames - 1: self.slider.setValue(0)
            self.timer.start()
            self.btn_play.setText("⏸ Pause")

    def next_frame(self):
        if self.current_frame < self.num_frames - 1:
            self.slider.setValue(self.current_frame + 1)
        else:
            self.timer.stop()
            self.btn_play.setText("▶ Play")

    def step_forward(self):
        self.timer.stop()
        self.btn_play.setText("▶ Play")
        if self.current_frame < self.num_frames - 1:
            self.slider.setValue(self.current_frame + 1)

    def step_backward(self):
        self.timer.stop()
        self.btn_play.setText("▶ Play")
        if self.current_frame > 0:
            self.slider.setValue(self.current_frame - 1)

    def on_slider_change(self, value):
        self.current_frame = value
        self.update_plot()

    def update_plot(self, frame_idx=None):
        frame = frame_idx if frame_idx is not None else self.current_frame
        if frame >= self.num_frames: frame = self.num_frames - 1 
            
        vmax = self.vmax_traj[frame]
        km = self.km_traj[frame]
        
        v_model = (vmax * self.s_plot) / (km + self.s_plot)
        self.line_mm.set_data(self.s_plot, v_model)
        
        target_v_calc = (vmax * self.target_s) / (km + self.target_s)
        self.line_residu.set_data([self.target_s, self.target_s], [self.target_v_exp, target_v_calc])
        
        v_fit_all = (vmax * self.s_data) / (km + self.s_data)
        ssr = np.sum((self.v_data - v_fit_all)**2)
        
        if frame < self.num_frames - 10:
            status = "Descent in progress..."
            box_color = 'white'
            edge_color = 'gray'
        elif frame < self.num_frames - 5:
            status = "[ WARNING ] Σ Squared Error increased! Step rejected."
            box_color = '#ffcccc'
            edge_color = 'red'
        else:
            status = "[ OK ] Convergence (Minimum reached)"
            box_color = '#d4edda'
            edge_color = 'green'
        
        global_str = (f"Step: {frame} / {self.num_frames - 1}\n"
                      f"{status}\n\n"
                      f"Tested Parameters:\n"
                      f"  • Vmax = {vmax:.2f}\n"
                      f"  • Km = {km:.2f}\n\n"
                      f"Global Error (Σ Squared Error): {ssr:.1f}")
        self.text_global.set_text(global_str)
        self.text_global.set_bbox(dict(facecolor=box_color, edgecolor=edge_color, alpha=0.9))
        
        residu_brut = target_v_calc - self.target_v_exp
        carre_residu = residu_brut**2
        detail_str = (f"Detail for target point ([S]0 = {self.target_s:.1f}):\n"
                      f"v_calc = ({vmax:.1f} * {self.target_s:.1f}) / ({km:.1f} + {self.target_s:.1f}) = {target_v_calc:.1f}\n"
                      f"v_exp = {self.target_v_exp:.1f}\n"
                      f"Error = v_calc - v_exp = {target_v_calc:.1f} - {self.target_v_exp:.1f} = {residu_brut:.2f}\n"
                      f"Squared Error = ({residu_brut:.2f})² = {carre_residu:.2f}")
        self.text_detail.set_text(detail_str)
        
        steps = np.arange(frame + 1)
        
        self.line_traj_vmax.set_data(steps, self.vmax_traj[:frame + 1])
        self.pt_vmax.set_data([frame], [vmax])
        self.ax_vmax.set_ylim(min(self.vmax_traj) * 0.9, max(self.vmax_traj) * 1.1)
        
        self.line_traj_km.set_data(steps, self.km_traj[:frame + 1])
        self.pt_km.set_data([frame], [km])
        self.ax_km.set_ylim(min(self.km_traj) * 0.9, max(self.km_traj) * 1.1)

        self.line_traj_ssr.set_data(steps, self.ssr_traj[:frame + 1])
        self.pt_ssr.set_data([frame], [self.ssr_traj[frame]])
        self.ax_ssr.set_ylim(min(self.ssr_traj) * 0.9, max(self.ssr_traj) * 1.1)
        
        if frame_idx is None:
            QApplication.processEvents()
            self.canvas.draw()
            
        return self.line_mm, self.line_residu, self.text_global, self.text_detail, self.line_traj_vmax, self.line_traj_km, self.pt_vmax, self.pt_km, self.line_traj_ssr, self.pt_ssr

    def save_gif(self):
        was_active = self.timer.isActive()
        if was_active:
            self.timer.stop()
            self.btn_play.setText("▶ Play")
            
        self.btn_save.setText("⏳ Saving...")
        self.btn_save.setEnabled(False)
        QApplication.processEvents() 
        
        try:
            anim = animation.FuncAnimation(self.figure, self.update_plot, 
                                           frames=self.num_frames, blit=False, repeat=False)
            gif_filename = 'MM_Fit_Animation.gif'
            anim.save(gif_filename, writer='pillow', fps=15)
            QMessageBox.information(self, "Success", f"Animation saved to:\n{gif_filename}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save: {str(e)}")
        finally:
            self.btn_save.setText("💾 Save GIF")
            self.btn_save.setEnabled(True)
            self.update_plot() 
            if was_active:
                self.timer.start()
                self.btn_play.setText("⏸ Pause")


class MainWindow(QMainWindow):
    """The main application window for MM-Fit v6.8"""

    STYLE_ACTION = "QPushButton { background-color: #5DC8A2; color: white; border-radius: 5px; padding: 5px; font-weight: bold; border: none; min-height: 25px; } QPushButton:hover { background-color: #7ED4B4; }"
    STYLE_UTILITY = "QPushButton { background-color: #5B88A5; color: white; border-radius: 5px; padding: 5px; font-weight: bold; border: none; min-height: 25px; } QPushButton:hover { background-color: #79A2BC; }"
    STYLE_SECONDARY = "QPushButton { background-color: #708090; color: white; border-radius: 5px; padding: 5px; font-weight: bold; border: none; min-height: 25px; } QPushButton:hover { background-color: #8492A0; }"
    STYLE_WARNING = "QPushButton { background-color: #D4AC0D; color: white; border-radius: 5px; padding: 5px; font-weight: bold; border: none; min-height: 25px; } QPushButton:hover { background-color: #E7BF3A; }"
    STYLE_QUIT = "QPushButton { background-color: #C0392B; color: white; border-radius: 5px; padding: 5px; font-weight: bold; border: none; min-height: 25px; } QPushButton:hover { background-color: #D9534F; }"

    @staticmethod
    def format_units(text):
        """Converts user input with ^ and _ to Matplotlib LaTeX syntax."""
        if not text: 
            return ""
        res = re.sub(r'\^([-\d\w]+)', r'$^{\1}$', text)
        res = re.sub(r'_([-\d\w]+)', r'$_{\1}$', res)
        return res

    def __init__(self):
        super().__init__()
        
        self.excluded_data = {} 
        self.column_checkboxes = {} 
        self.processed_data_series_lb = [] 
        self.Km_best = None 
        self.series_colors = [] 
        self.series_markers = ['o', 'D', '^', 's', 'v', '*']
        self.howtofit_window = None 
        self.fits = []  # Stores fit results (data, popt, stats) for each series
        
        self.x_unit = ""
        self.y_unit = ""

        # Settings window
        self.cone_pct = 10.0                 # Cone width = outlier threshold, in % of the fitted value
        self.show_outlier_circles = True     # Red circles around the outliers on the residual plots
        self.color_history = []              # Every palette drawn, to go back to a previous one
        self.color_pos = -1
        self.lb_window = None
        self.random_colors()

        self.hover_data = [] 
        self._hover_cid = None
        
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowTitle(f"JMB-Scripts MM-fit - v{VERSION}")
        self.resize(1200, 700)
        
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)

        main_layout = QHBoxLayout(self.central_widget)
        
        self._create_widgets()
        self._create_layouts(main_layout)
        self._connect_signals()
        self._apply_styles()

    def _create_widgets(self):
        self.column_panel = QWidget()
        self.column_layout = QVBoxLayout(self.column_panel)
        
        self.data_table = QTableWidget()
        self.data_table.setColumnCount(1)
        self.data_table.setHorizontalHeaderLabels(["[S]0"])
        self.data_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        
        self.paste_button = QPushButton("1- Paste from Excel")
        self.fit_button = QPushButton("2- MM-Fit")
        self.lineweaver_burk_button = QPushButton("3- LB plot")
        self.exclusion_button = QPushButton("(4- Exclude data)")
        self.settings_button = QPushButton("⚙ Settings")
        self.save_graph_button = QPushButton("Save MM Plot")
        self.print_button = QPushButton("Print Report")
        self.reset_button = QPushButton("Reset")
        self.howtofit_button = QPushButton("How-To-Fit") 
        self.quit_button = QPushButton("Quit")
        
        self.figure = Figure(figsize=(10, 6), dpi=100, constrained_layout=True)
        self.canvas = FigureCanvas(self.figure)

    def _create_layouts(self, main_layout):
        self.column_layout.addWidget(QLabel("Series:"))
        self.column_layout.addStretch()
        
        buttons_layout = QVBoxLayout()
        buttons_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        buttons_layout.addWidget(self.paste_button)
        buttons_layout.addWidget(self.fit_button)
        buttons_layout.addWidget(self.lineweaver_burk_button)
        buttons_layout.addWidget(self.exclusion_button)
        buttons_layout.addWidget(self.settings_button)
        buttons_layout.addWidget(self.save_graph_button)
        buttons_layout.addWidget(self.print_button)
        buttons_layout.addWidget(self.reset_button)
        buttons_layout.addWidget(self.howtofit_button) 
        buttons_layout.addWidget(self.quit_button)
        
        graph_layout = QVBoxLayout()
        graph_layout.addWidget(self.canvas, 1)
        
        self.hover_label = QLabel("")
        self.hover_label.setStyleSheet("color: #666; font-size: 12px; padding: 5px;")
        self.hover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        graph_layout.addWidget(self.hover_label, 0)
        
        main_layout.addWidget(self.column_panel)
        main_layout.addWidget(self.data_table, 1) 
        main_layout.addLayout(buttons_layout)
        main_layout.addLayout(graph_layout, 3)     

    def _connect_signals(self):
        self.paste_button.clicked.connect(self.paste_from_excel)
        self.fit_button.clicked.connect(self.fit_data)
        self.lineweaver_burk_button.clicked.connect(self.show_lineweaver_burk)
        self.exclusion_button.clicked.connect(self.open_exclusion_gui)
        self.settings_button.clicked.connect(self.open_settings)
        self.save_graph_button.clicked.connect(self.save_graph)
        self.print_button.clicked.connect(self.print_report)
        self.reset_button.clicked.connect(self.reset_data)
        self.howtofit_button.clicked.connect(self.open_howtofit) 
        self.quit_button.clicked.connect(self.close)

    def _apply_styles(self):
        self.paste_button.setStyleSheet(self.STYLE_UTILITY)
        self.fit_button.setStyleSheet(self.STYLE_ACTION)
        self.lineweaver_burk_button.setStyleSheet(self.STYLE_ACTION)
        self.exclusion_button.setStyleSheet(self.STYLE_SECONDARY)
        self.settings_button.setStyleSheet(self.STYLE_SECONDARY)
        self.save_graph_button.setStyleSheet(self.STYLE_UTILITY)
        self.print_button.setStyleSheet(self.STYLE_UTILITY)
        self.reset_button.setStyleSheet(self.STYLE_WARNING)
        self.howtofit_button.setStyleSheet(self.STYLE_ACTION) 
        self.quit_button.setStyleSheet(self.STYLE_QUIT)

    # ------------------------------------------------------------------
    #  SETTINGS (units, colors, cone, outlier circles)
    # ------------------------------------------------------------------
    def open_settings(self):
        SettingsDialog(self).exec()

    def cone_fraction(self):
        return self.cone_pct / 100.0

    def cone_text(self):
        """Cone width for labels: '10', '7.5'..."""
        return f"{self.cone_pct:g}"

    def is_outlier(self, v_exp, v_theo):
        """A point is an outlier when it is outside the cone (± cone_pct % of the fitted value)."""
        return v_theo != 0 and abs(v_exp - v_theo) > self.cone_fraction() * abs(v_theo)

    def random_colors(self):
        """Draw a new palette and add it at the end of the history."""
        current = self.series_colors
        colors = list(plt.cm.tab10.colors)
        for _ in range(20):                    # a palette different from the current one
            random.shuffle(colors)
            if colors != current:
                break
        self.color_history.append(list(colors))
        self.set_color_pos(len(self.color_history) - 1)

    def previous_colors(self):
        if self.color_pos > 0:
            self.set_color_pos(self.color_pos - 1)

    def next_colors(self):
        if self.color_pos < len(self.color_history) - 1:
            self.set_color_pos(self.color_pos + 1)

    def set_color_pos(self, pos):
        self.color_pos = pos
        self.series_colors = self.color_history[pos]

    def refresh_plots(self):
        """Draw again the plots already shown, with the current settings."""
        if self.fits:
            self.fit_data()
        if self.lb_window is not None and self.lb_window.isVisible():
            self.lb_window.series_colors = self.series_colors
            self.lb_window.x_unit = self.x_unit
            self.lb_window.y_unit = self.y_unit
            self.lb_window._update_plot()

    def open_howtofit(self):
        if self.howtofit_window is None or not self.howtofit_window.isVisible():
            self.howtofit_window = PedagogicalSimulation(self)
        self.howtofit_window.show()
        self.howtofit_window.raise_()
        self.howtofit_window.activateWindow()

    def paste_from_excel(self):
        clipboard = QApplication.clipboard()
        text = clipboard.text().strip()
        if not text:
            return

        rows = text.split('\n')
        
        try:
            float(rows[0].split('\t')[0].replace(',', '.'))
            is_header = False
        except (ValueError, IndexError):
            is_header = True

        if is_header:
            rows = rows[1:]
            if not rows:
                QMessageBox.warning(self, "No Data", "Header detected, but no data rows found.")
                return

        s_values_test = []
        for row in rows:
            vals = row.split('\t')
            if vals:
                try:
                    s_values_test.append(float(vals[0].replace(',', '.')))
                except ValueError:
                    pass
        
        if 0.0 not in s_values_test:
            reply = QMessageBox.question(self, "/!\\ Warning /!\\", 
                                         "/!\\ Warning /!\\\n\nThe origin point (0,0) is missing\n\nDo you still want to proceed?",
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.No:
                return 
                
        if s_values_test and s_values_test != sorted(s_values_test):
            reply = QMessageBox.question(self, "/!\\ Warning /!\\", 
                                         "/!\\ Warning /!\\\n\nData are not sorted from smallest to biggest\n\nDo you still want to proceed?",
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.No:
                return 
        self.reset_data()
        
        num_cols = len(rows[0].split('\t')) + 1
        self.data_table.setColumnCount(num_cols)
        
        headers = ["Include"] + [f"v{i}" for i in range(num_cols - 2)]
        headers.insert(1, "[S]")
        self.data_table.setHorizontalHeaderLabels(headers)
        self.data_table.setRowCount(len(rows))

        self.random_colors()

        for i, row in enumerate(rows):
            checkbox_item = QTableWidgetItem()
            checkbox_item.setCheckState(Qt.CheckState.Checked)
            self.data_table.setItem(i, 0, checkbox_item)
            
            values = row.split('\t')
            for j, value in enumerate(values):
                clean_val = value.replace(',', '.')
                self.data_table.setItem(i, j + 1, QTableWidgetItem(clean_val))

        self.data_table.resizeColumnsToContents()
        self._update_column_panel(headers)

    def _warn_fit_error(self, label, exc):
        QMessageBox.warning(self, "Fitting Error", f"Could not fit series {label}: {exc}")

    def fit_data(self):
        if self.data_table.rowCount() == 0:
            QMessageBox.warning(self, "No Data", "Please paste data before fitting.")
            return

        processed_data_series_mm, self.processed_data_series_lb = self._get_data_from_table()

        if not processed_data_series_mm:
            QMessageBox.warning(self, "Select Data", "Please select at least one valid data series to fit.")
            return

        self.hover_data = []
        fits = self._build_mm_figure(self.figure, processed_data_series_mm,
                                     hover=self.hover_data, legend_fontsize=8,
                                     on_error=self._warn_fit_error)
        self.fits = fits  # Store for ExclusionDialog

        best_km = float('inf')
        for data, popt, stats in fits:
            if stats['km'] > 0 and stats['km'] < best_km:
                best_km = stats['km']
                self.Km_best = (data['label'], stats['km'])

        if self._hover_cid:
            self.canvas.mpl_disconnect(self._hover_cid)
        self._hover_cid = self.canvas.mpl_connect("motion_notify_event", self._on_hover)

        self.canvas.draw()

    def _build_mm_figure(self, fig, series_list, hover=None, legend_fontsize=8, on_error=None, main_ratio=4):
        """Build a Michaelis-Menten graph with one residual panel per series in `fig`.

        This function is used by both the screen (`fit_data`) and the printed report,
        so both outputs match by construction (same ratios, invisible Vmax / Vmax/2 / Km
        lines that set the automatic scale, same legend, and same colors). Only the figure
        size and font sizes differ. Returns [(data, popt, stats)] for successfully fitted series."""
        fig.clear()
        num_series = len(series_list)
        gs = fig.add_gridspec(num_series + 1, 1, height_ratios=[main_ratio] + [1] * num_series)
        ax_mm = fig.add_subplot(gs[0])
        residual_axes = []
        fits = []
        shared_residual_ax = None

        for i, data in enumerate(series_list):
            try:
                popt, pcov = curve_fit(self.michaelis_menten,
                                       data['s_fit'], data['v_fit'],
                                       p0=[np.max(data['v_fit']), np.mean(data['s_fit'])])
                stats = self._calculate_fit_statistics(popt, pcov, data['s_fit'], data['v_fit'])

                self._plot_mm_series(ax_mm, data, popt, stats, i, num_series, hover)
                ax_res = self._plot_residuals(fig, gs[i + 1], shared_residual_ax, data, popt, i, num_series, hover)

                if shared_residual_ax is None:
                    shared_residual_ax = ax_res

                residual_axes.append(ax_res)
                fits.append((data, popt, stats))

            except (RuntimeError, ValueError) as e:
                if on_error:
                    on_error(data['label'], e)

        x_label = f"[S]_0 ({self.x_unit})" if self.x_unit else "[S]_0"
        y_label = f"v_0 ({self.y_unit})" if self.y_unit else "v_0"

        ax_mm.set_xlabel(self.format_units(x_label))
        ax_mm.set_ylabel(self.format_units(y_label))
        ax_mm.set_title("Michaelis-Menten Kinetics")
        ax_mm.legend(fontsize=legend_fontsize, markerscale=0.6, labelspacing=0.4)

        ymin, ymax = ax_mm.get_ylim()
        if ymax > 0:
            order = np.floor(np.log10(ymax))
            new_ymax = np.ceil(ymax / (10**order)) * (10**order)
            ax_mm.set_ylim(0, new_ymax)
        else:
            ax_mm.set_ylim(0, ymax)

        scientific_formatter = ScalarFormatter(useMathText=True)
        scientific_formatter.set_scientific(True)
        scientific_formatter.set_powerlimits((-2, 2))

        ax_mm.yaxis.set_major_formatter(scientific_formatter)
        ax_mm.xaxis.set_major_formatter(scientific_formatter)

        if residual_axes:
            residual_axes[-1].set_xlabel(self.format_units(x_label))
            residual_axes[-1].xaxis.set_major_formatter(scientific_formatter)

        return fits

    def _on_hover(self, event):
        if event.inaxes is None:
            self.hover_label.setText("")
            return
            
        match_found = False
        if hasattr(self, 'hover_data') and self.hover_data:
            for scatter, x_arr, y_arr, label, color, plot_type in self.hover_data:
                if event.inaxes != scatter.axes:
                    continue
                    
                contained, info = scatter.contains(event)
                if contained:
                    ind = info['ind'][0]
                    x_val = x_arr[ind]
                    y_val = y_arr[ind]
                    
                    # Units are shown on the axes; no units in the hover text
                    if plot_type == 'mm':
                        text = f"Série : {label}   |   [S]₀ = {x_val:.2e}   |   v₀ = {y_val:.2e}"
                    else:
                        text = f"Série : {label}   |   [S]₀ = {x_val:.2e}   |   Résidu = {y_val:.2e}"
                        
                    self.hover_label.setText(text)
                    match_found = True
                    break
                    
        if not match_found:
            self.hover_label.setText("")

    def show_lineweaver_burk(self):
        if not self.processed_data_series_lb:
            QMessageBox.warning(self, "Warning", "Please load and fit data first.")
            return

        self.lb_window = LineweaverBurkWindow(self.processed_data_series_lb, self.excluded_data, self.data_table, self.Km_best, self.series_colors, self.series_markers, self.x_unit, self.y_unit, self)
        self.lb_window.show()

    def open_exclusion_gui(self):
        if self.data_table.rowCount() == 0:
            QMessageBox.warning(self, "No Data", "Please paste data first.")
            return
        
        s_values, v_values = self._get_data_for_exclusion_dialog()
        
        def on_apply(new_exclusions):
            self.excluded_data = new_exclusions
            self.fit_data() 
            
        dialog = ExclusionDialog(s_values, v_values, self.excluded_data, on_apply, self, self.fits, self.x_unit,
                                 is_outlier=self.is_outlier)
        dialog.exec()

    def _get_data_from_table(self):
        series_mm, series_lb = [], []
        
        for col_idx in range(2, self.data_table.columnCount()):
            if col_idx not in self.column_checkboxes or not self.column_checkboxes[col_idx].isChecked():
                continue
            
            data = {'s_fit': [], 'v_fit': [], 'excluded_s': [], 'excluded_v': [], 'original_s': [], 'original_v': []}
            excluded_indices = self.excluded_data.get(col_idx - 2, set()) 

            for row_idx in range(self.data_table.rowCount()):
                if self.data_table.item(row_idx, 0) and self.data_table.item(row_idx, 0).checkState() == Qt.CheckState.Checked:
                    try:
                        s_val = float(self.data_table.item(row_idx, 1).text())
                        v_val = float(self.data_table.item(row_idx, col_idx).text())
                        
                        if row_idx not in excluded_indices:
                            data['s_fit'].append(s_val)
                            data['v_fit'].append(v_val)
                        else:
                            data['excluded_s'].append(s_val)
                            data['excluded_v'].append(v_val)
                        
                        if s_val != 0 and v_val != 0:
                            data['original_s'].append(s_val)
                            data['original_v'].append(v_val)
                    except (ValueError, AttributeError):
                        continue 
            
            if len(data['s_fit']) >= 2:
                for key in data: data[key] = np.array(data[key])
                data['label'] = self.data_table.horizontalHeaderItem(col_idx).text()
                series_mm.append(data)
                
                series_lb.append((1/data['original_s'] if data['original_s'].size > 0 else np.array([]), 
                                  1/data['original_v'] if data['original_v'].size > 0 else np.array([]), 
                                  data['label'], data['original_s'], data['original_v']))
                
        return series_mm, series_lb
    
    def _calculate_fit_statistics(self, popt, pcov, s_fit, v_fit):
        vmax, km = popt
        perr = np.sqrt(np.diag(pcov))
        vmax_se, km_se = perr
        
        vmax_rse = (vmax_se / abs(vmax)) * 100 if vmax != 0 else np.inf
        km_rse = (km_se / abs(km)) * 100 if km != 0 else np.inf

        ss_res = np.sum((v_fit - self.michaelis_menten(s_fit, *popt))**2)
        ss_tot = np.sum((v_fit - np.mean(v_fit))**2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
        
        return {'vmax': vmax, 'km': km, 'r_squared': r_squared, 
                'vmax_se': vmax_se, 'km_se': km_se, 
                'vmax_rse': vmax_rse, 'km_rse': km_rse}

    def _plot_mm_series(self, ax, data, popt, stats, index, total, hover=None):
        color = self.series_colors[index % len(self.series_colors)]
        marker = self.series_markers[index % len(self.series_markers)] 
        
        scatter = ax.scatter(data['s_fit'], data['v_fit'], label=f"Data {data['label']}", color=color, marker=marker, s=30)
        if hover is not None:
            hover.append((scatter, data['s_fit'], data['v_fit'], data['label'], color, 'mm'))
        
        if data['excluded_s'].size > 0:
            scatter_ex = ax.scatter(data['excluded_s'], data['excluded_v'], color=color, marker='x', alpha=0.5, s=30)
            if hover is not None:
                hover.append((scatter_ex, data['excluded_s'], data['excluded_v'], data['label'] + " (Exclu)", color, 'mm'))
       
        s_max = np.max(np.concatenate((data['s_fit'], data['excluded_s']))) if np.concatenate((data['s_fit'], data['excluded_s'])).size > 0 else 1
        s_plot = np.linspace(0, s_max * 1.2, 100)
        
        unit_y_str = f" {self.format_units(self.y_unit)}" if self.y_unit else ""
        unit_x_str = f" {self.format_units(self.x_unit)}" if self.x_unit else ""
        
        fit_label = (f"Fit {data['label']} (R²={stats['r_squared']:.3f})\n"
                     f"$V_{{max}}$ = {stats['vmax']:.2e}{unit_y_str} (± {stats['vmax_se']:.1e} | {stats['vmax_rse']:.0f}%)\n"
                     f"$K_m$   = {stats['km']:.2e}{unit_x_str} (± {stats['km_se']:.1e} | {stats['km_rse']:.0f}%)")
        
        ax.plot(s_plot, self.michaelis_menten(s_plot, *popt), '-', label=fit_label, color=color)
        
        # Invisible lines force Matplotlib to include Vmax and Km in the automatic scale
        # KEEP THESE LINES to be sure that the scale allows the manual trace of Vmax
        ax.axhline(y=stats['vmax'], color=color, linestyle='--', linewidth=1, alpha=0)
        ax.axhline(y=stats['vmax'] / 2, color=color, linestyle='--', linewidth=1, alpha=0)
        ax.axvline(x=stats['km'], color=color, linestyle='--', linewidth=1, alpha=0)
        # Invisible lines force Matplotlib to include Vmax and Km in the automatic scale
    def _plot_residuals(self, fig, subplot_spec, share_ax, data, popt, index, total, hover=None):
        ax_res = fig.add_subplot(subplot_spec, sharex=share_ax)
        color = self.series_colors[index % len(self.series_colors)]
        marker = self.series_markers[index % len(self.series_markers)] 
        
        residuals = data['v_fit'] - self.michaelis_menten(data['s_fit'], *popt)
        cone = self.cone_fraction()          # Cone width set in Settings (10% by default)
        pct = self.cone_text()
        circles = self.show_outlier_circles

        # Tolerance for each data point (cone width x the theoretical value)
        tolerance_per_point = cone * np.abs(self.michaelis_menten(data['s_fit'], *popt))
        
        # Separate points inside and outside the cone
        in_cone_mask = np.abs(residuals) <= tolerance_per_point
        out_of_cone_mask = ~in_cone_mask
        
        # Plot all points using their series color
        scatter_all = ax_res.scatter(data['s_fit'], residuals, color=color, marker=marker, s=30)
        if hover is not None:
            hover.append((scatter_all, data['s_fit'], residuals, data['label'] + " (Résidu)", color, 'res'))
        
        # Add a red circle around points outside the cone (can be hidden in Settings)
        if circles and np.any(out_of_cone_mask):
            ax_res.scatter(data['s_fit'][out_of_cone_mask], residuals[out_of_cone_mask],
                          marker='o', s=80, facecolors='none', edgecolors='red', linewidths=1.5, zorder=10)
            if hover is not None:
                # Add the points again for hover (the circle alone has no associated data)
                hover.append((scatter_all, data['s_fit'][out_of_cone_mask], residuals[out_of_cone_mask],
                              data['label'] + f" (Résidu >{pct}%)", 'red', 'res'))
        
        # Excluded points
        if data['excluded_s'].size > 0:
            excluded_residuals = data['excluded_v'] - self.michaelis_menten(data['excluded_s'], *popt)
            excluded_tolerance = cone * np.abs(self.michaelis_menten(data['excluded_s'], *popt))
            
            in_cone_excl = np.abs(excluded_residuals) <= excluded_tolerance
            out_of_cone_excl = ~in_cone_excl
            
            # Plot all excluded points using their series color
            scatter_excl = ax_res.scatter(data['excluded_s'], excluded_residuals,
                                           color=color, marker='x', alpha=0.5, s=30)
            if hover is not None:
                hover.append((scatter_excl, data['excluded_s'], excluded_residuals,
                              data['label'] + " (Résidu Exclu)", color, 'res'))
            
            # Add a red circle around excluded points outside the cone
            if circles and np.any(out_of_cone_excl):
                ax_res.scatter(data['excluded_s'][out_of_cone_excl], excluded_residuals[out_of_cone_excl],
                               marker='o', s=80, facecolors='none', edgecolors='red', linewidths=1.5, alpha=0.7, zorder=10)
                if hover is not None:
                    hover.append((scatter_excl, data['excluded_s'][out_of_cone_excl], excluded_residuals[out_of_cone_excl],
                                  data['label'] + f" (Résidu Exclu >{pct}%)", 'red', 'res'))
        
        ax_res.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
        
        if data['excluded_s'].size > 0:
            all_s = np.concatenate((data['s_fit'], data['excluded_s']))
            all_res = np.concatenate((residuals, excluded_residuals))
        else:
            all_s = data['s_fit']
            all_res = residuals
            
        s_max = np.max(all_s) if all_s.size > 0 else 1
        s_plot_res = np.linspace(0, s_max * 1.2, 100)
        
        # Tolerance of ± cone width of the theoretical value (proportional cone)
        tolerance = cone * np.abs(self.michaelis_menten(s_plot_res, *popt))
        max_tolerance = np.max(tolerance) if tolerance.size > 0 else 1.0
        
        max_val = np.max(np.abs(all_res)) if all_res.size > 0 else 1.0
        if max_val == 0: max_val = 1.0
        
        # Take the maximum of the residuals and tolerance, with a 5% margin
        y_lim_raw = max(max_val * 1.05, max_tolerance * 1.05)
        
        # Round to a convenient value (1, 1.5, 2, 2.5, 3, etc.) in scientific notation
        if y_lim_raw > 0:
            order = np.floor(np.log10(y_lim_raw))
            factor = y_lim_raw / (10 ** order)
            # Round up to the next multiple of 0.5 (0.5, 1.0, 1.5, 2.0, ...)
            rounded_factor = np.ceil(factor / 0.5) * 0.5
            # Minimum of 0.5 to avoid overly tight axes
            rounded_factor = max(rounded_factor, 0.5)
            y_lim = rounded_factor * (10 ** order)
        else:
            y_lim = 1.0
        
        # Clip the cone to the axis limits
        tolerance = np.minimum(tolerance, y_lim)
        ax_res.fill_between(s_plot_res, -tolerance, tolerance, color=color, alpha=0.15, linewidth=0)
        ax_res.set_ylim(-y_lim, y_lim)
        
        ax_res.set_ylabel("Residuals")
        ax_res.yaxis.set_major_formatter(FormatStrFormatter('%.2e'))
        
        if index < total - 1:
            ax_res.tick_params(axis='x', labelbottom=False)
        return ax_res

    def _update_column_panel(self, headers):
        for checkbox in self.column_checkboxes.values():
            checkbox.deleteLater()
        self.column_checkboxes.clear()

        for col in range(2, self.data_table.columnCount()):
            checkbox = QCheckBox(headers[col])
            checkbox.setChecked(True)
            self.column_layout.insertWidget(self.column_layout.count() - 1, checkbox)
            self.column_checkboxes[col] = checkbox
    
    def _get_data_for_exclusion_dialog(self):
        s_values, v_values = [], {}
        for row in range(self.data_table.rowCount()):
            try:
                s_values.append(float(self.data_table.item(row, 1).text()))
            except (ValueError, AttributeError):
                s_values.append(np.nan) 
            
            for col in range(2, self.data_table.columnCount()):
                v_values.setdefault(col - 2, [])
                try:
                    v_values[col - 2].append(float(self.data_table.item(row, col).text()))
                except (ValueError, AttributeError):
                    v_values[col - 2].append(np.nan) 
        return s_values, v_values

    # ==================================================================
    #  PRINTED REPORT
    # ==================================================================
    @staticmethod
    def _to_unicode_sub_sup(text):
        if not text:
            return ""
        replacements = {
            '^-1': '⁻¹', '^-2': '⁻²', '^-3': '⁻³',
            '^1': '¹', '^2': '²', '^3': '³', '^4': '⁴', '^5': '⁵', '^6': '⁶',
            '_0': '₀', '_1': '₁', '_2': '₂', '_3': '₃', '_4': '₄', '_5': '₅', '_max': 'ₘₐₓ'
        }
        for k, v in replacements.items():
            text = text.replace(k, v)
        return text

    @staticmethod
    def _format_report_number(text):
        """Adaptive formatting: 3 significant figures; use scientific notation only
        outside the readable range (0.01–1000)."""
        try:
            v = float(text)
        except (ValueError, TypeError):
            return text
        if v == 0:
            return "0"
        if 1e-2 <= abs(v) < 1e3:
            s = f"{v:.3g}"
            if 'e' not in s:
                return s
        return f"{v:.2E}"

    def _report_table_content(self):
        """Return report table content: (headers, units, rows[(text, excluded, is_outlier)])."""
        n_rows = self.data_table.rowCount()
        n_cols = self.data_table.columnCount() - 1
        headers, units, rows = [], [], []
        for j in range(n_cols):
            h_item = self.data_table.horizontalHeaderItem(j + 1)
            h = h_item.text() if h_item else ""
            if h == "[S]":
                h = "[S]0"
            headers.append(self._to_unicode_sub_sup(h))
            raw_unit = self.x_unit if j == 0 else self.y_unit
            units.append(f"({self._to_unicode_sub_sup(raw_unit)})" if raw_unit else "")
        
        # Map each series index to popt to calculate outliers
        series_popt = {}
        for idx, (data, popt, stats) in enumerate(self.fits):
            series_popt[idx] = popt
        
        for i in range(n_rows):
            item_0 = self.data_table.item(i, 0)
            row_excluded = bool(item_0 and item_0.checkState() != Qt.CheckState.Checked)
            cells = []
            for j in range(n_cols):
                item = self.data_table.item(i, j + 1)
                text = self._format_report_number(item.text() if item else "")
                if j == 0:
                    excluded = row_excluded
                    is_outlier = False  # [S]0 is not a residual
                else:
                    excluded = row_excluded or (i in self.excluded_data.get(j - 1, set()))
                    # Outlier: outside the cone set in Settings (10% by default).
                    # Shown in red even when the circles are hidden on the plot.
                    is_outlier = False
                    if series_popt:
                        # Get s and v
                        try:
                            s_item = self.data_table.item(i, 1)
                            if s_item:
                                s_val = float(s_item.text().replace(',', '.'))
                                v_val = float(item.text().replace(',', '.'))
                                if s_val > 0 and v_val > 0:
                                    series_idx = j - 1
                                    if series_idx in series_popt:
                                        vmax, km = series_popt[series_idx]
                                        v_theorique = (vmax * s_val) / (km + s_val)
                                        if v_theorique > 0:
                                            is_outlier = self.is_outlier(v_val, v_theorique)
                        except (ValueError, AttributeError):
                            pass
                cells.append((text, excluded, is_outlier))
            rows.append(cells)
        return headers, units, rows

    def _report_table_metrics(self, painter, content, pt, mm_x):
        """Measure the table in printer units for a given font size."""
        headers, units, rows = content
        font = QFont()
        font.setPointSizeF(pt)
        bold_font = QFont(font)
        bold_font.setBold(True)
        unit_font = QFont(font)
        unit_font.setItalic(True)
        unit_font.setPointSizeF(max(REPORT_TABLE_UNIT_MIN_PT, pt - 1))
        legend_font = QFont(font)
        legend_font.setPointSizeF(max(6, pt - 2))

        painter.setFont(font)
        fm = painter.fontMetrics()
        painter.setFont(bold_font)
        fm_b = painter.fontMetrics()
        painter.setFont(unit_font)
        fm_u = painter.fontMetrics()

        pad = fm.height() // 2
        row_h = fm.height() + pad
        col_widths = []
        for j, head in enumerate(headers):
            w = fm_b.horizontalAdvance(head)
            if units[j]:
                w = max(w, fm_u.horizontalAdvance(units[j]))
            for r in rows:
                w = max(w, fm.horizontalAdvance(r[j][0] + ("*" if r[j][1] else "")))
            col_widths.append(w + pad)
        return {'pt': pt, 'font': font, 'bold_font': bold_font, 'unit_font': unit_font,
                'row_h': row_h, 'legend_h': row_h, 'legend_font': legend_font,
                'col_widths': col_widths, 'width': sum(col_widths),
                'line_w': max(1, int(round(0.15 * mm_x)))}

    @staticmethod
    def _scale_table_to_width(m, avail_w):
        if m['width'] > avail_w:
            k = avail_w / m['width']
            m = dict(m)
            m['col_widths'] = [w * k for w in m['col_widths']]
            m['width'] = avail_w
        return m

    def _plan_report_table(self, painter, content, avail_w, avail_h, mm_x):
        """Choose how to fit every row without silently truncating the table:
        1) Try a single block at 9, 8.5, then 8 pt.
        2) Otherwise use two side-by-side blocks at 8 pt.
        3) Otherwise continue the remaining rows on another page."""
        n = len(content[2])
        gap_x = REPORT_GAP_MM * mm_x
        if n == 0:
            return {'m': self._report_table_metrics(painter, content, REPORT_TABLE_FONT_PT[-1], mm_x),
                    'mode': 'single', 'height': 0, 'gap_x': gap_x}

        for pt in REPORT_TABLE_FONT_PT:
            m = self._report_table_metrics(painter, content, pt, mm_x)
            height = (2 + n) * m['row_h'] + m['legend_h']
            if m['width'] <= avail_w and height <= avail_h:
                return {'m': m, 'mode': 'single', 'height': height, 'gap_x': gap_x}

        m = self._report_table_metrics(painter, content, REPORT_TABLE_FONT_PT[-1], mm_x)
        if 2 * m['width'] + gap_x <= avail_w:
            rows_per_block = -(-n // 2)
            height = (2 + rows_per_block) * m['row_h'] + m['legend_h']
            if height <= avail_h:
                return {'m': m, 'mode': 'two_blocks', 'rows_per_block': rows_per_block,
                        'height': height, 'gap_x': gap_x}

        m = self._scale_table_to_width(m, avail_w)
        rows_first = max(0, min(n, int((avail_h - m['legend_h']) // m['row_h']) - 2))
        height = (2 + rows_first) * m['row_h'] + m['legend_h'] if rows_first > 0 else 0
        return {'m': m, 'mode': 'paginate', 'rows_first': rows_first,
                'height': height, 'gap_x': gap_x}

    def _draw_report_table(self, painter, content, m, x, y, row_slice):
        """Draw the header, units row, and rows in `row_slice` starting at (x, y)."""
        headers, units, rows = content
        widths, row_h = m['col_widths'], m['row_h']
        border = QPen(QColor(70, 70, 70))
        border.setWidth(m['line_w'])
        black = QPen(Qt.black)

        # Header
        cx = x
        for j, head in enumerate(headers):
            rect = QRectF(cx, y, widths[j], row_h)
            painter.fillRect(rect, QColor(225, 225, 225))
            painter.setPen(border)
            painter.drawRect(rect)
            painter.setPen(black)
            painter.setFont(m['bold_font'])
            painter.drawText(rect, Qt.AlignCenter, head)
            cx += widths[j]

        # Units
        cx = x
        y_units = y + row_h
        for j in range(len(headers)):
            rect = QRectF(cx, y_units, widths[j], row_h)
            painter.fillRect(rect, QColor(242, 242, 242))
            painter.setPen(border)
            painter.drawRect(rect)
            if units[j]:
                painter.setPen(black)
                painter.setFont(m['unit_font'])
                painter.drawText(rect, Qt.AlignCenter, units[j])
            cx += widths[j]

        # Data
        painter.setFont(m['font'])
        row_y = y_units + row_h
        for cells in rows[row_slice]:
            cx = x
            for j, (text, excluded, is_outlier) in enumerate(cells):
                rect = QRectF(cx, row_y, widths[j], row_h)
                
                text_color = Qt.red if is_outlier else Qt.black
                display_text = text + "*" if excluded else text
                if is_outlier or excluded:
                    bold_font = QFont(m['font'])
                    bold_font.setBold(True)
                    painter.setFont(bold_font)
                else:
                    painter.setFont(m['font'])
                
                painter.setPen(border)
                painter.drawRect(rect)
                painter.setPen(QPen(text_color))
                painter.drawText(rect, Qt.AlignCenter, display_text)
                cx += widths[j]
            row_y += row_h

        legend_rect = QRectF(x, row_y, sum(widths), m['legend_h'])
        painter.setPen(black)
        painter.setFont(m['legend_font'])
        painter.drawText(legend_rect, Qt.AlignLeft | Qt.AlignVCenter,
                        f"red outlier (>{self.cone_text()}%)   * excluded")

    def _paint_report_graph(self, painter, plot_rect, printer):
        """Draw the report graph using the same plotting function as the screen.

        Render the figure at the rectangle's physical size (1 pt on screen equals 1 pt on
        paper), using vector output where available."""
        w_in = plot_rect.width() / printer.logicalDpiX()
        h_in = plot_rect.height() / printer.logicalDpiY()
        fig = Figure(figsize=(w_in, h_in), dpi=100, constrained_layout=True)
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        FigureCanvasAgg(fig)                 # Required to measure the legend
        series, _ = self._get_data_from_table()

        rc = dict(REPORT_GRAPH_RC)
        rc['svg.fonttype'] = 'path'          # Convert text to paths to prevent font substitution
        with plt.rc_context(rc):
            if series:
                # Keep the legend (3 lines per series) from overwhelming the graph:
                # reduce its font by 0.5 pt (minimum 5 pt) while it exceeds
                # 80% of the main panel's height
                legend_pt = REPORT_GRAPH_LEGEND_PT
                while True:
                    self._build_mm_figure(fig, series, hover=None,
                                          legend_fontsize=legend_pt,
                                          main_ratio=max(4, 2 * len(series)),
                                          on_error=(self._warn_fit_error if legend_pt == REPORT_GRAPH_LEGEND_PT else None))
                    if legend_pt <= 5:
                        break
                    try:
                        fig.canvas.draw()
                        ax = fig.axes[0]
                        leg = ax.get_legend()
                        r = fig.canvas.get_renderer()
                        too_big = (leg is not None and
                                   leg.get_window_extent(r).height > 0.8 * ax.get_window_extent(r).height)
                    except Exception:
                        too_big = False
                    if not too_big:
                        break
                    legend_pt -= 0.5
            if QSvgRenderer is not None:
                buf = io.BytesIO()
                fig.savefig(buf, format='svg')
                renderer = QSvgRenderer(QByteArray(buf.getvalue()))
                if renderer.isValid():
                    renderer.render(painter, plot_rect)
                    return
            # Fallback: high-resolution PNG without cropping (the figure already fills the rectangle)
            buf = io.BytesIO()
            fig.savefig(buf, format='png', dpi=600)
            image = QImage.fromData(buf.getvalue())
            painter.drawImage(plot_rect, image)

    def _render_report(self, printer):
        painter = QPainter(printer)
        try:
            page_rect = printer.pageRect()
            mm_x = printer.logicalDpiX() / 25.4
            mm_y = printer.logicalDpiY() / 25.4
            margin_x = REPORT_MARGIN_MM * mm_x
            margin_y = REPORT_MARGIN_MM * mm_y
            gap = REPORT_GAP_MM * mm_y

            left = page_rect.x() + margin_x
            top = page_rect.y() + margin_y
            page_w = page_rect.width() - 2 * margin_x
            page_h = page_rect.height() - 2 * margin_y

            content = self._report_table_content()
            plan = self._plan_report_table(painter, content, page_w,
                                           page_h * REPORT_TABLE_MAX_FRACTION, mm_x)
            table_h = plan['height']

            # The graph uses the space left after the table
            graph_h = page_h - table_h - (gap if table_h > 0 else 0)
            plot_rect = QRectF(left, top, page_w, graph_h)
            self._paint_report_graph(painter, plot_rect, printer)

            m = plan['m']
            n = len(content[2])
            table_top = plot_rect.bottom() + gap
            if plan['mode'] == 'single' and table_h > 0:
                self._draw_report_table(painter, content, m, left, table_top, slice(0, n))
            elif plan['mode'] == 'two_blocks':
                rpb = plan['rows_per_block']
                for b in range(2):
                    x = left + b * (m['width'] + plan['gap_x'])
                    self._draw_report_table(painter, content, m, x, table_top,
                                            slice(b * rpb, (b + 1) * rpb))
            elif plan['mode'] == 'paginate':
                first = plan['rows_first']
                if first > 0:
                    self._draw_report_table(painter, content, m, left, table_top, slice(0, first))
                per_page = max(1, int((page_h - m['legend_h']) // m['row_h']) - 2)
                start = first
                while start < n:
                    printer.newPage()
                    self._draw_report_table(painter, content, m, left, top,
                                            slice(start, start + per_page))
                    start += per_page
        finally:
            painter.end()

    def print_report(self):
        if self.data_table.rowCount() == 0:
            QMessageBox.warning(self, "No Data", "Please paste data before printing a report.")
            return

        printer = QPrinter(QPrinter.HighResolution)
        printer.setPageSize(QPrinter.A4)
        printer.setOrientation(QPrinter.Portrait)

        dialog = QPrintDialog(printer, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._render_report(printer)

    def _print_figure(self, figure, parent=None):
        """Generic method for printing any figure (e.g. Lineweaver-Burk)."""
        printer = QPrinter(QPrinter.HighResolution)
        printer.setPageSize(QPrinter.A4)
        printer.setOrientation(QPrinter.Portrait)
        
        dialog = QPrintDialog(printer, parent if parent else self)
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            painter = QPainter(printer)
            page_rect = printer.pageRect()
            margin = int(REPORT_MARGIN_MM * printer.logicalDpiX() / 25.4)
            
            page_w = page_rect.width() - 2 * margin
            page_h = page_rect.height() - 2 * margin
            
            # Export the figure as a high-resolution image
            buffer = io.BytesIO()
            figure.savefig(buffer, format='png', dpi=300, bbox_inches='tight', pad_inches=0.1)
            image = QImage.fromData(buffer.getvalue())
            
            # Fit the image on the page while preserving its aspect ratio
            img_ratio = image.width() / max(image.height(), 1)
            rect_ratio = page_w / max(page_h, 1)
            
            if img_ratio > rect_ratio:
                draw_w = page_w
                draw_h = page_w / img_ratio
            else:
                draw_h = page_h
                draw_w = page_h * img_ratio
                
            dest_rect = QRectF(
                page_rect.x() + margin + (page_w - draw_w) / 2,
                page_rect.y() + margin + (page_h - draw_h) / 2,
                draw_w, draw_h
            )
            
            painter.drawImage(dest_rect, image)
            painter.end()
    def save_graph(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Save plot", "", "Images (*.png *.jpg *.pdf)")
        if file_path:
            self.figure.savefig(file_path, bbox_inches='tight', dpi=600, pad_inches=0.2)
            QMessageBox.information(self, "Plot Saved", f"The plot has been saved to:\n{file_path}")

    def reset_data(self):
        self.x_unit = ""
        self.y_unit = ""
        self.data_table.clearContents()
        self.data_table.setRowCount(0)
        self.data_table.setColumnCount(1)
        self.data_table.setHorizontalHeaderLabels(["[S]"])
        self._update_column_panel([])
        self.excluded_data.clear()
        self.fits = []
        self.processed_data_series_lb = []
        self.hover_data = []
        if self._hover_cid:
            self.canvas.mpl_disconnect(self._hover_cid)
            self._hover_cid = None
        self.hover_label.setText("")
        self.figure.clear()
        self.canvas.draw()

    @staticmethod
    def michaelis_menten(s, vmax, km):
        return (vmax * s) / (km + s)


class LineweaverBurkWindow(QMainWindow):
    def __init__(self, lb_series_data, excluded_data, data_table, km_best, series_colors, series_markers, x_unit, y_unit, parent=None):
        super().__init__(parent)
        self.lb_series_data = lb_series_data
        self.excluded_data = excluded_data
        self.data_table = data_table
        self.km_best = km_best
        self.series_colors = series_colors 
        self.series_markers = series_markers 
        self.x_unit = x_unit
        self.y_unit = y_unit
        self._setup_ui()
        self._prepare_data_and_plot()

    @staticmethod
    def linear_model(x, m, c):
        return m * x + c
        
    def _setup_ui(self):
        self.setWindowTitle("Lineweaver-Burk Plot")
        self.resize(800, 700)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        self.figure = Figure(figsize=(8, 6), dpi=100, constrained_layout=True)
        self.canvas = FigureCanvas(self.figure)
        self.ax = self.figure.add_subplot(111)
        main_layout.addWidget(self.canvas)

        controls_layout = QHBoxLayout()
        self.show_fit_checkbox = QCheckBox("Display linear fit")
        self.show_fit_checkbox.stateChanged.connect(self._prepare_data_and_plot)
        controls_layout.addWidget(self.show_fit_checkbox)
        controls_layout.addStretch()

        scale_layout = QGridLayout()
        self.xmin_input, self.xmax_input = QLineEdit(), QLineEdit()
        self.ymin_input, self.ymax_input = QLineEdit(), QLineEdit()
        self.xmin_input.setPlaceholderText("X min")
        self.xmax_input.setPlaceholderText("X max")
        self.ymin_input.setPlaceholderText("Y min")
        self.ymax_input.setPlaceholderText("Y max")
        scale_layout.addWidget(QLabel("X:"), 0, 0); scale_layout.addWidget(self.xmin_input, 0, 1); scale_layout.addWidget(self.xmax_input, 0, 2)
        scale_layout.addWidget(QLabel("Y:"), 1, 0); scale_layout.addWidget(self.ymin_input, 1, 1); scale_layout.addWidget(self.ymax_input, 1, 2)
        controls_layout.addLayout(scale_layout)

        apply_button = QPushButton("Apply Scale"); apply_button.clicked.connect(self._prepare_data_and_plot)
        apply_button.setStyleSheet(MainWindow.STYLE_SECONDARY)
        
        print_button = QPushButton("Print"); print_button.clicked.connect(lambda: self.parent()._print_figure(self.figure, self))
        print_button.setStyleSheet(MainWindow.STYLE_UTILITY) 
        
        close_button = QPushButton("Close")
        close_button.setStyleSheet(MainWindow.STYLE_QUIT)
        close_button.clicked.connect(self.close)
        
        controls_layout.addWidget(apply_button)
        controls_layout.addWidget(print_button)
        controls_layout.addWidget(close_button)
        main_layout.addLayout(controls_layout)

    def _prepare_data_and_plot(self):
        self.lb_plot_data = []
        
        for i, (_, _, label, _, _) in enumerate(self.lb_series_data):
            series_data = {'label': label, 'included_inv_s': [], 'included_inv_v': [], 'excluded_inv_s': [], 'excluded_inv_v': []}
            excluded_indices = self.excluded_data.get(i, set())
            
            for row in range(self.data_table.rowCount()):
                if self.data_table.item(row, 0) and self.data_table.item(row, 0).checkState() == Qt.CheckState.Checked:
                    try:
                        s_val = float(self.data_table.item(row, 1).text())
                        v_val = float(self.data_table.item(row, i + 2).text())
                        if s_val != 0 and v_val != 0:
                            inv_s, inv_v = 1/s_val, 1/v_val
                            if row not in excluded_indices:
                                series_data['included_inv_s'].append(inv_s)
                                series_data['included_inv_v'].append(inv_v)
                            else:
                                series_data['excluded_inv_s'].append(inv_s)
                                series_data['excluded_inv_v'].append(inv_v)
                    except (ValueError, AttributeError):
                        continue 
            self.lb_plot_data.append(series_data)
        
        self._update_plot()

    def _update_plot(self):
        self.ax.clear()
        show_fit = self.show_fit_checkbox.isChecked()
        all_inv_s, all_inv_v, x_intercepts = [], [], []
        fit_lines = []  # Store (popt, color, fit_label) for redrawing after set_xlim

        # Collect all points (included and excluded) to calculate the limits
        for i, data in enumerate(self.lb_plot_data):
            color = self.series_colors[i % len(self.series_colors)]
            marker = self.series_markers[i % len(self.series_markers)]
            
            all_inv_s.extend(data['included_inv_s'])
            all_inv_s.extend(data['excluded_inv_s'])
            all_inv_v.extend(data['included_inv_v'])
            all_inv_v.extend(data['excluded_inv_v'])
        
        # Plot the points
        for i, data in enumerate(self.lb_plot_data):
            color = self.series_colors[i % len(self.series_colors)]
            marker = self.series_markers[i % len(self.series_markers)] 
            
            self.ax.scatter(data['included_inv_s'], data['included_inv_v'], label=f"Series {data['label']}", color=color, marker=marker, s=30)
            self.ax.scatter(data['excluded_inv_s'], data['excluded_inv_v'], color=color, alpha=0.5, marker='x', s=30)

            if show_fit and data['included_inv_s']:
                try:
                    x_data = np.array(data['included_inv_s'])
                    y_data = np.array(data['included_inv_v'])
                    
                    popt, pcov = curve_fit(self.linear_model, x_data, y_data)
                    slope, intercept = popt
                    
                    perr = np.sqrt(np.diag(pcov))
                    slope_se, intercept_se = perr
                    
                    vmax_rse = (intercept_se / abs(intercept)) * 100 if intercept != 0 else np.inf
                    km_rse = np.sqrt((slope_se / slope)**2 + (intercept_se / intercept)**2) * 100 if slope != 0 and intercept != 0 else np.inf

                    lb_vmax = 1 / intercept if intercept != 0 else np.inf
                    lb_km = slope / intercept if intercept != 0 else np.inf
                    x_intercept = -1 / lb_km if lb_km != 0 else 0
                    x_intercepts.append(x_intercept)

                    lb_vmax_se = (vmax_rse / 100) * abs(lb_vmax) if np.isfinite(vmax_rse) and np.isfinite(lb_vmax) else np.inf
                    lb_km_se = (km_rse / 100) * abs(lb_km) if np.isfinite(km_rse) and np.isfinite(lb_km) else np.inf
                    
                    ss_res = np.sum((y_data - self.linear_model(x_data, *popt))**2)
                    ss_tot = np.sum((y_data - np.mean(y_data))**2)
                    r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
                    
                    unit_y_str = f" {MainWindow.format_units(self.y_unit)}" if self.y_unit else ""
                    unit_x_str = f" {MainWindow.format_units(self.x_unit)}" if self.x_unit else ""

                    fit_label = (f"Fit {data['label']} (R²={r_squared:.3f})\n"
                                 f"$V_{{max}}$ = {lb_vmax:.2e}{unit_y_str} (± {lb_vmax_se:.1e} | {vmax_rse:.0f}%)\n"
                                 f"$K_m$   = {lb_km:.2e}{unit_x_str} (± {lb_km_se:.1e} | {km_rse:.0f}%)")
                    # Store for redrawing after set_xlim
                    fit_lines.append((popt, color, fit_label))

                except (ValueError, TypeError, RuntimeError):
                    pass 
        
        min_x_auto = -1.0
        if x_intercepts and min(x_intercepts) < 0:
            min_x_auto = min(x_intercepts) * 1.2
        elif self.km_best: 
            _, km_val = self.km_best
            if km_val > 0:
                min_x_auto = (-1 / km_val) * 1.2
        elif all_inv_s and min(all_inv_s) >= 0:
            min_x_auto = -0.1 * max(all_inv_s)
        
        max_x_auto = max(all_inv_s) * 1.2 if all_inv_s else 1.0
        min_y_auto = min(all_inv_v) * 1.2 if all_inv_v and min(all_inv_v) < 0 else -0.1 * (max(all_inv_v) if all_inv_v else 1)
        max_y_auto = max(all_inv_v) * 1.2 if all_inv_v else 1.0
        
        try:
            xmin = float(self.xmin_input.text()) if self.xmin_input.text() else min_x_auto
            xmax = float(self.xmax_input.text()) if self.xmax_input.text() else max_x_auto
            ymin = float(self.ymin_input.text()) if self.ymin_input.text() else min_y_auto
            ymax = float(self.ymax_input.text()) if self.ymax_input.text() else max_y_auto
            self.ax.set_xlim(xmin, xmax); self.ax.set_ylim(ymin, ymax)
        except ValueError:
            self.ax.set_xlim(min_x_auto, max_x_auto); self.ax.set_ylim(min_y_auto, max_y_auto)

        # Redraw the regression lines using the final X limits
        for popt, color, fit_label in fit_lines:
            s_plot = np.linspace(xmin, xmax, 100)
            self.ax.plot(s_plot, self.linear_model(s_plot, *popt), '-', color=color, label=fit_label)

        self.ax.axvline(x=0, color='black', linewidth=1.5); self.ax.axhline(y=0, color='black', linewidth=1.5)
        
        x_lb_label = f"1/[S]_0 (1 / {self.x_unit})" if self.x_unit else "1/[S]_0"
        y_lb_label = f"1/v_0 (1 / {self.y_unit})" if self.y_unit else "1/v_0"
        self.ax.set_xlabel(MainWindow.format_units(x_lb_label))
        self.ax.set_ylabel(MainWindow.format_units(y_lb_label))
        
        formatter = ScalarFormatter(useMathText=True)
        formatter.set_scientific(True)
        formatter.set_powerlimits((-2, 2))
        self.ax.xaxis.set_major_formatter(formatter)
        self.ax.yaxis.set_major_formatter(formatter)
        
        self.ax.set_title("Lineweaver-Burk Plot"); self.ax.legend(fontsize='small'); self.ax.grid(True)
        self.canvas.draw()


class ExclusionDialog(QDialog):
    def __init__(self, s_values, v_values, initial_exclusions, apply_callback, parent=None, fits=None, x_unit="",
                 is_outlier=None):
        super().__init__(parent)
        self.apply_callback = apply_callback 
        self.checkboxes = [] 
        self.fits = fits or []  # List of (data, popt, stats) for each series
        self.x_unit = x_unit
        # Outlier test of the main window (cone width set in Settings); 10% if none is given
        self.outlier_test = is_outlier or (lambda v, th: th != 0 and abs(v - th) > 0.10 * abs(th))
        self._setup_ui(s_values, v_values, initial_exclusions)

    def _is_outlier(self, s_val, v_exp, v_idx):
        """Check whether a point is an outlier (outside the cone of the last fit)."""
        if not self.fits or v_idx >= len(self.fits):
            return False
        
        data, popt, stats = self.fits[v_idx]
        vmax, km = popt
        v_theorique = (vmax * s_val) / (km + s_val) if (km + s_val) > 0 else 0
        return self.outlier_test(v_exp, v_theorique)

    def _setup_ui(self, s_values, v_values, initial_exclusions):
        self.setWindowTitle("Exclude Data Points")
        self.resize(650, 450) 
        
        main_layout = QVBoxLayout(self)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        grid_widget = QWidget()
        grid = QGridLayout(grid_widget)
        grid.setSpacing(0) 

        grid_widget.setStyleSheet("""
            QLabel { border: 1px solid #d3d3d3; padding: 4px; }
            QLabel.outlier { color: red; font-weight: bold; border: 1px solid #d3d3d3; padding: 4px; }
            QCheckBox { border: 1px solid #d3d3d3; padding: 4px; margin: 0px; }
        """)

        grid.addWidget(QLabel("<b>#</b>"), 0, 0, Qt.AlignmentFlag.AlignCenter) 
        grid.addWidget(QLabel("<b>[S]0</b>"), 0, 1, Qt.AlignmentFlag.AlignCenter)
        for v_idx in v_values:
            grid.addWidget(QLabel(f"<b>Series v{v_idx}</b>"), 0, 2 + v_idx * 2, 1, 2, Qt.AlignmentFlag.AlignCenter)

        for row_idx, s_val in enumerate(s_values):
            grid.addWidget(QLabel(str(row_idx + 1)), row_idx + 1, 0, Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(QLabel(f"{s_val:.2E}" if not np.isnan(s_val) else "N/A"), row_idx + 1, 1, Qt.AlignmentFlag.AlignCenter)
            
            for v_idx, v_list in v_values.items():
                is_excluded = row_idx in initial_exclusions.get(v_idx, set())
                cb = QCheckBox()
                cb.setChecked(is_excluded)
                self.checkboxes.append((v_idx, row_idx, cb)) 
                
                v_val_str = ""
                if row_idx < len(v_list) and not np.isnan(v_list[row_idx]):
                    v_val = v_list[row_idx]
                    v_val_str = f"{v_val:.2E}"
                    
                    # Check whether this is an outlier
                    is_outlier = self._is_outlier(s_val, v_val, v_idx)
                    label = QLabel(v_val_str)
                    if is_outlier:
                        label.setProperty("class", "outlier")
                    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    grid.addWidget(label, row_idx + 1, 3 + v_idx * 2, Qt.AlignmentFlag.AlignCenter)
                else:
                    grid.addWidget(QLabel(""), row_idx + 1, 3 + v_idx * 2, Qt.AlignmentFlag.AlignCenter)
                
                grid.addWidget(cb, row_idx + 1, 2 + v_idx * 2, Qt.AlignmentFlag.AlignCenter)
        
        scroll_area.setWidget(grid_widget)
        main_layout.addWidget(scroll_area)
        
        button_layout = QHBoxLayout()
        apply_button = QPushButton("Apply and Re-Fit")
        apply_button.clicked.connect(self._apply_and_close)
        apply_button.setStyleSheet(MainWindow.STYLE_ACTION)
        
        button_layout.addStretch()
        button_layout.addWidget(apply_button)
        button_layout.addStretch()
        main_layout.addLayout(button_layout)

    def _apply_and_close(self):
        new_exclusions = {}
        for v_idx, row_idx, cb in self.checkboxes:
            if cb.isChecked():
                new_exclusions.setdefault(v_idx, set()).add(row_idx)
        self.apply_callback(new_exclusions)
        self.accept()



# =============================================================================
# Animated Splash Screen – Pac-Man eats a hexagon (substrate)
# Pure QPainter, no Matplotlib, no external images.
# =============================================================================
class MMFitSplashScreen(QWidget):
    """Simple splash: Pac-Man chomps toward a hexagon (the substrate)."""

    DURATION_MS = 3000
    FRAME_MS    = 40

    def __init__(self):
        super().__init__(None,
            Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.SplashScreen)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setFixedSize(480, 240)
        screen = QApplication.primaryScreen().geometry()
        self.move(
            screen.x() + (screen.width()  - self.width())  // 2,
            screen.y() + (screen.height() - self.height()) // 2,
        )
        self._tick       = 0
        self._max_ticks  = self.DURATION_MS // self.FRAME_MS
        self._pacman_x   = 60.0
        self._target_x   = 290.0
        self._eaten      = False
        self._mouth_open = 0.0
        self._mouth_dir  = 1
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._step)
        self._timer.start(self.FRAME_MS)

    def _step(self):
        self._tick += 1
        if not self._eaten:
            speed = (self._target_x - 20 - self._pacman_x) / max(1, self._max_ticks * 0.45)
            self._pacman_x = min(self._pacman_x + speed, self._target_x - 20)
            if self._pacman_x >= self._target_x - 22:
                self._eaten = True
        self._mouth_open += 0.1 * self._mouth_dir
        if self._mouth_open >= 1.0:
            self._mouth_open = 1.0; self._mouth_dir = -1
        elif self._mouth_open <= 0.0:
            self._mouth_open = 0.0; self._mouth_dir = 1
        self.update()
        if self._tick >= self._max_ticks:
            self._timer.stop(); self.close()

    def paintEvent(self, _event):
        import math
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        cy = H // 2
        p.fillRect(0, 0, W, H, QColor("#1a1a2e"))
        # dots ahead of Pac-Man
        p.setBrush(QBrush(QColor("#ffe66d")))
        p.setPen(Qt.NoPen)
        for dx in range(80, 350, 28):
            if dx > self._pacman_x + 18:
                p.drawEllipse(QPointF(dx, cy), 4, 4)
        # hexagon substrate
        if not self._eaten:
            pts = QPolygonF()
            for i in range(6):
                a = math.radians(60 * i - 30)
                pts.append(QPointF(self._target_x + 22 * math.cos(a),
                                   cy             + 22 * math.sin(a)))
            p.setBrush(QBrush(QColor("#ff6b6b")))
            p.setPen(QPen(QColor("#cc3333"), 1))
            p.drawPolygon(pts)
        # Pac-Man body
        r   = 28
        ang = int(self._mouth_open * 35)
        p.setBrush(QBrush(QColor("#ffe66d")))
        p.setPen(QPen(QColor("#cc9900"), 1))
        p.drawPie(int(self._pacman_x) - r, cy - r,
                  r * 2, r * 2, ang * 16, (360 - 2 * ang) * 16)
        # title
        p.setPen(QColor("#e0e0e0"))
        p.setFont(QFont("Arial", 22, QFont.Bold))
        p.drawText(QRectF(0, H * 0.60, W, 40), Qt.AlignHCenter, "MM-Fit")
        p.setPen(QColor("#888888"))
        p.setFont(QFont("Arial", 11))
        p.drawText(QRectF(0, H * 0.78, W, 28), Qt.AlignHCenter, "is starting…")
        p.setPen(QPen(QColor("#44446a"), 2))
        p.setBrush(Qt.NoBrush)
        p.drawRect(1, 1, W - 2, H - 2)
        p.end()

# --- Application Entry Point ---
if __name__ == '__main__':
    app = QApplication(sys.argv)

    splash = MMFitSplashScreen()
    splash.show()
    app.processEvents()

    main_window = MainWindow()
    QTimer.singleShot(MMFitSplashScreen.DURATION_MS, main_window.show)

    sys.exit(app.exec())
