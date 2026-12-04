#!/usr/bin/env python3
"""Pic Sorter - a small GTK image triage tool for Linux."""

import os
import shutil
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gtk


DESTINATIONS = ("a", "b", "c", "d", "series")
IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".avif"
}


class PicSorter(Gtk.Window):
    def __init__(self):
        super().__init__(title="Pic Sorter")
        self.set_default_size(1100, 760)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("destroy", Gtk.main_quit)

        self.source_dir = None
        self.images = []
        self.current_index = 0
        self.buttons = []

        self._load_css()
        self._build_ui()
        self._choose_source()

    def _load_css(self):
        css = Gtk.CssProvider()
        css.load_from_data(b"""
            window { background: #171a21; color: #e8ecf2; }
            .title { font-size: 22px; font-weight: bold; color: #f4f6fa; }
            .subtitle { color: #a7b0bf; }
            .status { color: #a7b0bf; padding: 10px 0; }
            button.sort-button {
                min-height: 62px; min-width: 130px; border-radius: 10px;
                font-size: 18px; font-weight: bold; color: #f4f6fa;
                background: #252b36; border: 1px solid #3d4655;
            }
            button.sort-button:hover { background: #303949; border-color: #6aa9ff; }
            button.sort-button:focus { background: #315d90; border: 2px solid #8bc1ff; }
            button.folder-button { padding: 8px 14px; }
            .preview { background: #0f1116; border-radius: 12px; }
        """)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def _build_ui(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.set_border_width(24)
        self.add(outer)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        outer.pack_start(header, False, False, 0)
        heading = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        header.pack_start(heading, True, True, 0)
        title = Gtk.Label(label="Pic Sorter", xalign=0)
        title.get_style_context().add_class("title")
        heading.pack_start(title, False, False, 0)
        self.path_label = Gtk.Label(label="Choose a folder to begin", xalign=0)
        self.path_label.get_style_context().add_class("subtitle")
        heading.pack_start(self.path_label, False, False, 0)
        folder_button = Gtk.Button(label="Choose folder…")
        folder_button.get_style_context().add_class("folder-button")
        folder_button.connect("clicked", lambda _button: self._choose_source())
        header.pack_end(folder_button, False, False, 0)

        outer.pack_start(Gtk.Separator(), False, False, 18)

        self.preview = Gtk.Image()
        self.preview.get_style_context().add_class("preview")
        self.preview.set_size_request(600, 480)
        self.preview.set_halign(Gtk.Align.CENTER)
        self.preview.set_valign(Gtk.Align.CENTER)
        outer.pack_start(self.preview, True, True, 0)

        self.status_label = Gtk.Label(label="No folder selected", xalign=0.5)
        self.status_label.get_style_context().add_class("status")
        outer.pack_start(self.status_label, False, False, 0)

        buttons_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        buttons_box.set_halign(Gtk.Align.CENTER)
        outer.pack_start(buttons_box, False, False, 4)
        for destination in DESTINATIONS:
            button = Gtk.Button(label=destination.upper())
            button.get_style_context().add_class("sort-button")
            button.set_tooltip_text(f"Move image to sorted/{destination}")
            button.connect("clicked", self._sort_current, destination)
            self.buttons.append(button)
            buttons_box.pack_start(button, False, False, 0)

        hint = Gtk.Label(label="Use ← → or ↑ ↓ to select a destination, then press Enter. Escape closes the app.")
        hint.get_style_context().add_class("subtitle")
        hint.set_margin_top(12)
        outer.pack_start(hint, False, False, 0)

    def _choose_source(self):
        dialog = Gtk.FileChooserDialog(
            title="Choose image folder", parent=self,
            action=Gtk.FileChooserAction.SELECT_FOLDER,
        )
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                           Gtk.STOCK_OPEN, Gtk.ResponseType.ACCEPT)
        response = dialog.run()
        folder = dialog.get_filename() if response == Gtk.ResponseType.ACCEPT else None
        dialog.destroy()
        if folder:
            self._set_source(Path(folder))

    def _set_source(self, folder):
        self.source_dir = folder
        self.images = sorted(
            (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS),
            key=lambda p: p.name.lower(),
        )
        self.current_index = 0
        self.path_label.set_text(str(folder))
        for destination in DESTINATIONS:
            (folder / "sorted" / destination).mkdir(parents=True, exist_ok=True)
        self._show_current()
        if self.buttons:
            self.buttons[0].grab_focus()

    def _show_current(self):
        if not self.images:
            self.preview.clear()
            self.status_label.set_text("No supported images remain in this folder")
            return
        image_path = self.images[self.current_index]
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                str(image_path), 900, 520, True
            )
            self.preview.set_from_pixbuf(pixbuf)
        except Exception as error:
            self.preview.clear()
            self.status_label.set_text(f"Could not preview {image_path.name}: {error}")
            return
        self.status_label.set_text(
            f"{self.current_index + 1} of {len(self.images)}    {image_path.name}"
        )

    def _sort_current(self, _button, destination):
        if not self.images or not self.source_dir:
            return
        source = self.images[self.current_index]
        target_dir = self.source_dir / "sorted" / destination
        target = self._available_target(target_dir / source.name)
        try:
            shutil.move(str(source), str(target))
        except OSError as error:
            self.status_label.set_text(f"Could not move {source.name}: {error}")
            return
        self.images.pop(self.current_index)
        if self.current_index >= len(self.images):
            self.current_index = max(0, len(self.images) - 1)
        self._show_current()

    @staticmethod
    def _available_target(target):
        if not target.exists():
            return target
        number = 2
        while True:
            candidate = target.with_name(f"{target.stem} ({number}){target.suffix}")
            if not candidate.exists():
                return candidate
            number += 1

    def do_key_press_event(self, event):
        key = event.keyval
        if key == Gdk.KEY_Escape:
            self.close()
            return True
        if not self.buttons:
            return False
        focused = self.get_focus()
        current = self.buttons.index(focused) if focused in self.buttons else 0
        if key in (Gdk.KEY_Left, Gdk.KEY_Up):
            self.buttons[(current - 1) % len(self.buttons)].grab_focus()
            return True
        if key in (Gdk.KEY_Right, Gdk.KEY_Down):
            self.buttons[(current + 1) % len(self.buttons)].grab_focus()
            return True
        if key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.buttons[current].emit("clicked")
            return True
        return Gtk.Window.do_key_press_event(self, event)


def main():
    app = PicSorter()
    app.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
