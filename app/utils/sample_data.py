from __future__ import annotations

from app.logic import NoteService
from app.ui.app_services import AppServices

SAMPLE_NOTES = [
    ("Welcome to Voice Notes",
     "Tap the microphone on the home screen to record. Everything you say is converted to text "
     "on this device, with no internet connection.\n\n"
     "Open the mind map from the editor to see your note as connected topics. Drag nodes to rearrange "
     "them, pinch to zoom, and double tap a node to collapse its branch.\n\n"
     "Export any note as PDF or text, or export the mind map as a PNG or JPEG image from the menu.",
     ["welcome", "guide"]),
    ("Project planning meeting",
     "We reviewed the project timeline and agreed the design milestone moves to next Friday. "
     "The budget forecast still needs approval from finance before development can expand.\n\n"
     "Marketing will prepare the launch campaign while engineering focuses on performance and "
     "stability improvements. Customer feedback from the beta shows onboarding is the biggest friction.",
     ["work", "planning"]),
]


def seed_sample_data(services: AppServices) -> None:
    """Create a welcome folder and two sample notes, once, on first launch."""
    if services.settings.get("sample_seeded") == "1":
        return
    if services.notes.count_all() > 0:
        services.settings.set("sample_seeded", "1")
        return

    folder_id = services.folders.create("Getting started")
    service = NoteService(services.notes, services.mindmaps)
    for title, body, tags in SAMPLE_NOTES:
        note_id = services.notes.create(title=title, folder_id=folder_id)
        service.save_and_map(note_id, body, title)
        for tag in tags:
            services.tags.attach_to_note(note_id, tag)
    services.settings.set("sample_seeded", "1")
