from .activity import ClientActivityListView
from .clients import ClientDetailView, ClientDuplicateCheckView, ClientListCreateView
from .contacts import ClientContactDetailView, ClientContactListCreateView
from .notes import ClientNoteDetailView, ClientNoteListCreateView

__all__ = [
    "ClientActivityListView",
    "ClientContactDetailView",
    "ClientContactListCreateView",
    "ClientDetailView",
    "ClientDuplicateCheckView",
    "ClientListCreateView",
    "ClientNoteDetailView",
    "ClientNoteListCreateView",
]
