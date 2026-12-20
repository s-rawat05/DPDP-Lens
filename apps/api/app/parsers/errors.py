"""Parser errors. Each carries a plain-language ``user_message`` that the UI can show as-is."""

from __future__ import annotations


class ParserError(Exception):
    default_message = "We couldn't read this form."

    def __init__(self, user_message: str | None = None) -> None:
        self.user_message: str = user_message or self.default_message
        super().__init__(self.user_message)


class FormNeedsSignIn(ParserError):
    default_message = "This form needs sign-in. Make it public or upload a screenshot/PDF instead."


class FormClosed(ParserError):
    default_message = (
        "This form is no longer accepting responses, so we can't see its questions. "
        "Turn on 'Accepting responses' for a moment, or upload a screenshot/PDF instead."
    )


class NotAGoogleForm(ParserError):
    default_message = (
        "This doesn't look like a public Google Form link. Use the link from the form's Send button "
        "(it starts with docs.google.com/forms/ or forms.gle/)."
    )


class NoFormsFound(ParserError):
    default_message = "We couldn't find any forms on this website."


class UnreadableUpload(ParserError):
    default_message = "We couldn't read this photo. Try a sharper, flatter picture."


class FetchFailed(ParserError):
    """The page could not be fetched (blocked address, timeout, too large, unreachable...)."""

    default_message = "We couldn't open that link. Check the address and try again."
