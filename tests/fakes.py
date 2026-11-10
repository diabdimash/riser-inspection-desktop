"""A fake vision model for tests: same extract(img, prompt) as the real one, no network."""


class FakeVisionExtractor:
    """Returns the given replies in order, one per extract call.

    Pass one string, or a list for several photos. The image is ignored.
    Each (img, prompt) is kept in .calls.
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
