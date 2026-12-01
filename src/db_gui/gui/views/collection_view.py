"""Focused Database view: lists a database's collections.

Author: Cameron (added collection deletion with typed-name confirmation;
moved the view's callbacks into CollectionActions)
"""

from collections.abc import Callable
from dataclasses import dataclass

import customtkinter as ctk

from ...db.connection import PyMongoError

ERROR_COLOR = "#d9534f"
SUCCESS_COLOR = "#2e8b57"


@dataclass
class CollectionActions:
    """The functions the view calls. Each takes the database name first.

    Author: Cameron (grouped so the view takes 3 arguments, not 7)
    """

    back: Callable[[], None]
    list_collections: Callable[[str], list[str]]
    create_collection: Callable[[str, str], list[str]]
    open_collection: Callable[[str, str], None]
    delete_collection: Callable[[str, str], list[str]]


class CollectionView(ctk.CTkFrame):
    """Show collections available to the authenticated user."""

    def __init__(
        self, master: ctk.CTk, database: str, actions: CollectionActions
    ) -> None:
        super().__init__(master)
        self._database_name = database
        self._actions = actions
        # Names currently shown, so a delete can tell if it is the last one.
        self._collection_names: list[str] = []
        self._build_view()

    def _build_view(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            self,
            text=f"{self._database_name} collections",
            font=ctk.CTkFont(size=24, weight="bold"),
        ).grid(row=0, column=0, padx=30, pady=(30, 8), sticky="w")
        ctk.CTkLabel(
            self,
            text="Select a collection to continue.",
        ).grid(row=1, column=0, padx=30, pady=(0, 16), sticky="w")

        self._collections_list = ctk.CTkScrollableFrame(self, height=300)
        self._collections_list.grid(
            row=2, column=0, columnspan=2, padx=30, pady=10, sticky="nsew"
        )
        self._message_label = ctk.CTkLabel(self, text="", text_color=ERROR_COLOR)
        self._message_label.grid(
            row=4, column=0, columnspan=2, padx=30, sticky="w"
        )
        ctk.CTkButton(
            self, text="Add Collection", command=self._prompt_create_collections
        ).grid(row=3, column=0, padx=30, pady=20, sticky="w")
        ctk.CTkButton(
            self, text="Back", command=self._actions.back, width=120
        ).grid(row=3, column=1, padx=30, pady=20, sticky="e")
        self._populate_collections(
            self._actions.list_collections(self._database_name))

    def _populate_collections(self, collections: list[str]) -> None:
        """Clear the list and draw one row per collection.

        Author: Cameron (rows now come from _add_collection_row)
        """
        for child in self._collections_list.winfo_children():
            child.destroy()
        self._collection_names = list(collections)
        for collection in collections:
            self._add_collection_row(collection)

        if not collections:
            ctk.CTkLabel(self._collections_list, text="No collections were found.").pack(
                pady=20
            )

    def _add_collection_row(self, collection: str) -> None:
        """One row: the collection's open button plus a Delete button.

        Author: Cameron (same layout as DatabaseView._add_database_row)
        """
        row = ctk.CTkFrame(self._collections_list, fg_color="transparent")
        row.pack(fill="x", pady=4)
        ctk.CTkButton(
            row,
            text=collection,
            anchor="w",
            command=lambda: self._actions.open_collection(
                self._database_name, collection),
        ).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(
            row,
            text="Delete",
            width=90,
            command=lambda: self._prompt_delete_collection(collection),
        ).pack(side="right", padx=(8, 0))

    def _prompt_create_collections(self) -> None:
        collection_name = ctk.CTkInputDialog(
            text="Collection name:", title="Create collection"
        ).get_input()
        if collection_name is None:
            return

        try:
            collection = self._actions.create_collection(
                self._database_name, collection_name
            )
        except ValueError as error:
            self._show_message(str(error), is_error=True)
        except PyMongoError:
            self._show_message(
                "Could not create collection. Check its name and your permissions.",
                is_error=True,
            )
        else:
            self._show_message("")
            self._populate_collections(collection)

    def _prompt_delete_collection(self, collection: str) -> None:
        """Confirm by typed name, delete, then redraw the list.

        Author: Cameron
        """
        if not self._confirm_delete(collection):
            return
        try:
            remaining = self._actions.delete_collection(
                self._database_name, collection)
        except ValueError as error:
            self._show_message(str(error), is_error=True)
            return
        except PyMongoError:
            self._show_message(
                "Could not delete the collection. Check your permissions "
                "and connection.",
                is_error=True,
            )
            return
        self._populate_collections(remaining)
        self._show_message(self._describe_delete(collection, remaining))

    def _confirm_delete(self, collection: str) -> bool:
        """True only if the user typed the collection's exact name.

        Author: Cameron

        Typing the name (instead of clicking Yes) guards against deleting the
        wrong row by accident, since a delete cannot be undone.
        """
        typed = self._ask_for_collection_name(collection)
        if typed is None:
            return False  # cancelled: nothing to report
        if typed.strip() != collection:
            self._show_message(
                f"The name didn't match, so '{collection}' was not deleted.",
                is_error=True,
            )
            return False
        return True

    def _ask_for_collection_name(self, collection: str) -> str | None:
        """Show the confirmation dialog. Returns None if cancelled.

        Author: Cameron (separate method so tests can replace the dialog)
        """
        return ctk.CTkInputDialog(
            text=self._build_delete_warning(collection),
            title="Delete collection",
        ).get_input()

    def _build_delete_warning(self, collection: str) -> str:
        """Text for the confirmation dialog.

        Author: Cameron
        """
        warning = (
            f"Delete '{collection}' from '{self._database_name}'?\n\n"
            "All of its documents and indexes will be permanently removed. "
            "This cannot be undone.\n\n"
        )
        if self._collection_names == [collection]:
            # MongoDB drops a database once it has no collections left.
            warning += (
                "This is the last collection, so the "
                f"'{self._database_name}' database will be removed too.\n\n"
            )
        return warning + f"Type '{collection}' to confirm:"

    def _describe_delete(self, collection: str, remaining: list[str]) -> str:
        """Success message, noting when the database went away too.

        Author: Cameron
        """
        if remaining:
            return f"Deleted '{collection}'."
        return (
            f"Deleted '{collection}'. It was the last collection, so "
            f"'{self._database_name}' no longer exists."
        )

    def _show_message(self, text: str, is_error: bool = False) -> None:
        """Show a red error or green success message under the buttons.

        Author: Cameron
        """
        color = ERROR_COLOR if is_error else SUCCESS_COLOR
        self._message_label.configure(text=text, text_color=color)
