"""Test doubles for the vision-model interface.

``FakeVisionExtractor`` satisfies the same interface as
``lib.vision.VisionModelExtractor`` (an ``extract(img, prompt) -> str``
method) but never touches the network — it returns canned strings the test
supplies. Production uses the real extractor; tests use this one.
"""


class FakeVisionExtractor:
    """Return canned model text in order, one response per ``extract`` call.

    The image is ignored entirely — the point is that the test decides what
    "the model said." Pass a single string for the common one-photo case, or
    a list to drive several photos through one flow (a joint = BOX + PIN + RH
    photos), each with its own canned response.

    Records every ``(img, prompt)`` pair on ``.calls`` so a test can assert
    which prompt was sent.
    """

    def __init__(self, responses):
        if isinstance(responses, str):
            responses = [responses]
        self._responses = list(responses)
        self.calls = []

    def extract(self, img, prompt):
        self.calls.append((img, prompt))
        if not self._responses:
            raise AssertionError(
                "FakeVisionExtractor ran out of canned responses: extract() "
                "was called more times than responses were queued."
            )
        return self._responses.pop(0)
