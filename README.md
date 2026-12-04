# Pic Sorter

A small native GTK image sorter for Garuda Linux. Choose a folder, then sort its images into five automatically-created folders with the mouse or keyboard.

## Requirements

- Python 3
- GTK 3 and PyGObject (`python-gobject` on Arch/Garuda)

On a fresh Garuda installation:

```bash
sudo pacman -S python-gobject gtk3
```

## Run

```bash
python3 pic_sorter.py
```

The app creates this structure inside the chosen folder:

```text
chosen-folder/
└── sorted/
    ├── a/
    ├── b/
    ├── c/
    ├── d/
    ├── series/
    ├── hum/
    ├── move/
    └── trash/
```

Only supported image files in the chosen folder are shown. The app displays both the current image and the next image in the queue. Sorting moves the current image into the selected destination. If a filename already exists there, the new file receives a suffix such as `photo (2).jpg`.

## Controls

- Mouse: click a destination button.
- Click `Undo` to reverse the most recent sort from this session.
- Keyboard: use Left/Right or Up/Down to focus a button, then Enter to sort.
- Escape: close the app.
