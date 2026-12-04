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


DESTINATIONS = ("a", "b", "c", "d", "series", "hum", "move", "trash")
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
        self.history = []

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
                min-height: 62px; min-width: 110px; border-radius: 10px;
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

        previews = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        previews.set_homogeneous(True)
        outer.pack_start(previews, True, True, 0)

        current_panel, self.preview = self._make_preview_panel("Current image")
        next_panel, self.next_preview = self._make_preview_panel("Next image")
        previews.pack_start(current_panel, True, True, 0)
        previews.pack_start(next_panel, True, True, 0)

        self.status_label = Gtk.Label(label="No folder selected", xalign=0.5)
        self.status_label.get_style_context().add_class("status")
        outer.pack_start(self.status_label, False, False, 0)

        buttons_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        buttons_box.set_halign(Gtk.Align.CENTER)
        outer.pack_start(buttons_box, False, False, 4)
        self.undo_button = Gtk.Button(label="↶  Undo")
        self.undo_button.set_tooltip_text("Move the last sorted image back to the source folder")
        self.undo_button.connect("clicked", self._undo_last)
        buttons_box.pack_start(self.undo_button, False, False, 0)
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

    @staticmethod
    def _make_preview_panel(label_text):
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        label = Gtk.Label(label=label_text)
        label.get_style_context().add_class("subtitle")
        panel.pack_start(label, False, False, 0)
        image = Gtk.Image()
        image.get_style_context().add_class("preview")
        image.set_size_request(400, 420)
        image.set_halign(Gtk.Align.FILL)
        image.set_valign(Gtk.Align.FILL)
        panel.pack_start(image, True, True, 0)
        return panel, image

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
        self.history = []
        self.path_label.set_text(str(folder))
        for destination in DESTINATIONS:
            (folder / "sorted" / destination).mkdir(parents=True, exist_ok=True)
        self._show_current()
        if self.buttons:
            self.buttons[0].grab_focus()

    def _show_current(self):
        if not self.images:
            self.preview.clear()
            self.next_preview.clear()
            self.status_label.set_text("No supported images remain in this folder")
            return
        image_path = self.images[self.current_index]
        try:
            self._set_preview(self.preview, image_path)
        except Exception as error:
            self.preview.clear()
            self.status_label.set_text(f"Could not preview {image_path.name}: {error}")
            return
        next_index = self.current_index + 1
        if next_index < len(self.images):
            try:
                self._set_preview(self.next_preview, self.images[next_index])
            except Exception:
                self.next_preview.clear()
        else:
            self.next_preview.clear()
        self.status_label.set_text(
            f"{self.current_index + 1} of {len(self.images)}    {image_path.name}"
        )

    @staticmethod
    def _set_preview(widget, image_path):
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
            str(image_path), 700, 500, True
        )
        widget.set_from_pixbuf(pixbuf)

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
        self.history.append((source, target))
        self.images.pop(self.current_index)
        if self.current_index >= len(self.images):
            self.current_index = max(0, len(self.images) - 1)
        self._show_current()

    def _undo_last(self, _button):
        if not self.history:
            return
        source, target = self.history[-1]
        if not target.exists():
            self.status_label.set_text(f"Cannot undo: {target.name} is no longer available")
            return
        if source.exists():
            self.status_label.set_text(f"Cannot undo: {source.name} already exists in the source folder")
            return
        try:
            shutil.move(str(target), str(source))
        except OSError as error:
            self.status_label.set_text(f"Could not undo {source.name}: {error}")
            return
        self.history.pop()
        self.images.append(source)
        self.images.sort(key=lambda path: path.name.lower())
        self.current_index = self.images.index(source)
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
