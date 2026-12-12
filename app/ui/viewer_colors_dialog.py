"""Settings -> Viewer colours: palettes for the VTK viewer windows."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.viewer_colors import (
    ANTENNA_COLOR_FIELDS,
    ANTENNA_EFFECT_FIELDS,
    DEFAULT_ANTENNA_VTK_COLORS,
    DEFAULT_DESIGN_COLORS,
    DEFAULT_FIELD_COLORS,
    DESIGN_COLOR_FIELDS,
    DESIGN_EFFECT_FIELDS,
    FIELD_COLOR_FIELDS,
    FIELD_EFFECT_FIELDS,
    normalize_palette,
)


class ViewerColorsDialog(QDialog):
    """Edit the Field Viewer, 3D Design and Antenna VTK palettes.

    ``values()`` returns ``{"field": {...}, "design": {...}, "antenna": {...}}``.
    ``on_preview`` / ``on_restore`` let the main window apply a live preview
    without writing ``app_settings.json``; cancelling restores the snapshot.
    """

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        field_colors: dict | None = None,
        design_colors: dict | None = None,
        antenna_colors: dict | None = None,
        start_tab: str = "field",
        on_preview: Callable[[dict], None] | None = None,
        on_restore: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Viewer colours")
        self.setModal(True)
        self.resize(620, 680)
        self._on_preview = on_preview
        self._on_restore = on_restore
        self._previewed = False
        self._defaults = {
            "field": dict(DEFAULT_FIELD_COLORS),
            "design": dict(DEFAULT_DESIGN_COLORS),
            "antenna": dict(DEFAULT_ANTENNA_VTK_COLORS),
        }
        self._values = {
            "field": normalize_palette(field_colors, DEFAULT_FIELD_COLORS),
            "design": normalize_palette(design_colors, DEFAULT_DESIGN_COLORS),
            "antenna": normalize_palette(
                antenna_colors, DEFAULT_ANTENNA_VTK_COLORS
            ),
        }
        self._buttons: dict[str, dict[str, QPushButton]] = {
            "field": {},
            "design": {},
            "antenna": {},
        }
        self._spins: dict[str, dict[str, QDoubleSpinBox]] = {
            "field": {},
            "design": {},
            "antenna": {},
        }

        root = QVBoxLayout(self)
        note = QLabel(
            "These colours, opacity and transparency values apply to the VTK "
            "render windows: Field Viewer, 3D Design and the VTK antenna "
            "pattern (including their pop-outs). The 2D Mesh Viewer overlays "
            "stay under Settings -> Viewer settings -> Mesh colours."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #5d4037;")
        root.addWidget(note)

        tabs = QTabWidget()
        tabs.addTab(
            self._build_tab(
                "field",
                "Field Viewer",
                FIELD_COLOR_FIELDS,
                FIELD_EFFECT_FIELDS,
                "Background, geometry ghosts, axes, colour-bar text and opacity.",
            ),
            "Field Viewer",
        )
        tabs.addTab(
            self._build_tab(
                "design",
                "3D Design",
                DESIGN_COLOR_FIELDS,
                DESIGN_EFFECT_FIELDS,
                "Background, axes, overlays, selection and opacity.",
            ),
            "3D Design",
        )
        tabs.addTab(
            self._build_tab(
                "antenna",
                "Antenna Pattern 3D",
                ANTENNA_COLOR_FIELDS,
                ANTENNA_EFFECT_FIELDS,
                "Gradient background, surface/grid accents, opacity and transparency.",
            ),
            "Antenna 3D",
        )
        start_index = {"field": 0, "design": 1, "antenna": 2}.get(
            str(start_tab or "field").lower(), 0
        )
        tabs.setCurrentIndex(start_index)
        root.addWidget(tabs, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        if self._on_preview is not None:
            btn_preview = buttons.addButton(
                "Preview", QDialogButtonBox.ButtonRole.ApplyRole
            )
            btn_preview.setToolTip(
                "Apply the current palette to the open viewers without saving.\n"
                "Cancel restores the colours from when the dialog was opened."
            )
            btn_preview.clicked.connect(self._preview)
        root.addWidget(buttons)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

    # ------------------------------------------------------------- construction
    def _build_tab(
        self,
        group: str,
        title: str,
        fields: tuple[tuple[str, str, str], ...],
        effect_fields: tuple[tuple[str, str, str], ...],
        description: str,
    ) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel(description)
        heading.setWordWrap(True)
        layout.addWidget(heading)

        colour_box = QGroupBox(f"{title} - colours")
        colour_form = QFormLayout(colour_box)
        for key, label, tip in fields:
            button = QPushButton()
            button.setToolTip(tip)
            button.clicked.connect(
                lambda _checked=False, g=group, k=key, lab=label: self._choose(
                    g, k, lab
                )
            )
            self._buttons[group][key] = button
            colour_form.addRow(label, button)
        layout.addWidget(colour_box)

        effect_box = QGroupBox("Opacity / transparency")
        effect_form = QFormLayout(effect_box)
        for key, label, tip in effect_fields:
            spin = QDoubleSpinBox()
            spin.setRange(0.0, 100.0)
            spin.setDecimals(0)
            spin.setSingleStep(5.0)
            spin.setSuffix(" %")
            spin.setValue(float(self._values[group].get(key, 0.0)))
            spin.setToolTip(tip)
            spin.valueChanged.connect(
                lambda value, g=group, k=key: self._values[g].__setitem__(
                    k, float(value)
                )
            )
            self._spins[group][key] = spin
            effect_form.addRow(label, spin)
        layout.addWidget(effect_box)

        reset = QPushButton(f"Reset {title} to defaults")
        reset.setToolTip("Restore the built-in colours and opacity values for this tab.")
        reset.clicked.connect(lambda _checked=False, g=group: self._reset(g))
        layout.addWidget(reset)
        layout.addStretch(1)
        self._paint(group)
        return page

    # ------------------------------------------------------------------ editing
    def _paint(self, group: str | None = None) -> None:
        groups = (group,) if group else tuple(self._buttons)
        for name in groups:
            for key, button in self._buttons[name].items():
                color = QColor(self._values[name][key])
                button.setText(color.name())
                button.setStyleSheet(
                    f"background-color:{color.name()}; "
                    f"color:{'white' if color.lightness() < 128 else 'black'};"
                )

    def _choose(self, group: str, key: str, label: str) -> None:
        current = QColor(self._values[group][key])
        chosen = QColorDialog.getColor(current, self, f"{label} colour")
        if chosen.isValid():
            self._values[group][key] = chosen.name()
            self._paint(group)

    def _reset(self, group: str) -> None:
        self._values[group] = dict(self._defaults[group])
        for key, spin in self._spins[group].items():
            spin.blockSignals(True)
            spin.setValue(float(self._values[group].get(key, 0.0)))
            spin.blockSignals(False)
        self._paint(group)

    def values(self) -> dict:
        return {name: dict(values) for name, values in self._values.items()}

    # ----------------------------------------------------------------- lifecycle
    def _preview(self) -> None:
        if self._on_preview is None:
            return
        self._on_preview(self.values())
        self._previewed = True

    def reject(self) -> None:  # noqa: N802 - Qt override
        if self._previewed and self._on_restore is not None:
            self._on_restore()
            self._previewed = False
        super().reject()
