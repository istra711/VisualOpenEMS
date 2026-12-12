"""Settings -> Viewer colours: palettes for the VTK viewer windows."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QDialog,
    QDialogButtonBox,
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
    DEFAULT_ANTENNA_VTK_COLORS,
    DEFAULT_DESIGN_COLORS,
    DEFAULT_FIELD_COLORS,
    DESIGN_COLOR_FIELDS,
    FIELD_COLOR_FIELDS,
    normalize_colors,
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
            "field": normalize_colors(field_colors, DEFAULT_FIELD_COLORS),
            "design": normalize_colors(design_colors, DEFAULT_DESIGN_COLORS),
            "antenna": normalize_colors(
                antenna_colors, DEFAULT_ANTENNA_VTK_COLORS
            ),
        }
        self._buttons: dict[str, dict[str, QPushButton]] = {
            "field": {},
            "design": {},
            "antenna": {},
        }

        root = QVBoxLayout(self)
        note = QLabel(
            "These colours apply to the VTK render windows: Field Viewer, "
            "3D Design and the VTK antenna pattern (including their pop-outs). "
            "The 2D Mesh Viewer overlays stay under Settings -> Viewer settings "
            "-> Mesh colours."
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
                "Background, geometry ghosts, axes and colour-bar text.",
            ),
            "Field Viewer",
        )
        tabs.addTab(
            self._build_tab(
                "design",
                "3D Design",
                DESIGN_COLOR_FIELDS,
                "Background, axes, domain/NF2FF/port overlays and selection.",
            ),
            "3D Design",
        )
        tabs.addTab(
            self._build_tab(
                "antenna",
                "Antenna Pattern 3D",
                ANTENNA_COLOR_FIELDS,
                "Gradient background, reference grid, surface accents and bar.",
            ),
            "Antenna 3D",
        )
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
        description: str,
    ) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel(description)
        heading.setWordWrap(True)
        layout.addWidget(heading)

        box = QGroupBox(title)
        form = QFormLayout(box)
        for key, label, tip in fields:
            button = QPushButton()
            button.setToolTip(tip)
            button.clicked.connect(
                lambda _checked=False, g=group, k=key, lab=label: self._choose(
                    g, k, lab
                )
            )
            self._buttons[group][key] = button
            form.addRow(label, button)
        layout.addWidget(box)

        reset = QPushButton(f"Reset {title} to defaults")
        reset.setToolTip("Restore the built-in colours for this tab.")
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
