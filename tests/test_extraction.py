"""Tests for how extract_from_image reads the model's reply. Uses the fake, no network."""

import json

from PIL import Image

from fakes import FakeVisionExtractor
from lib.extraction import extract_from_image


def _img():
    """A throwaway image; the fake never looks at it."""
    return Image.new("RGB", (8, 8))


def _run(response, model="HMF"):
    """Run extract_from_image with a canned model response."""
    fake = FakeVisionExtractor(response)
    result = extract_from_image(_img(), "unused-key", model, extractor=fake)
    return result, fake


# Clean JSON gives the right Extraction

def test_clean_json_parses_into_extraction():
    response = json.dumps({
        "joint_number": "J-17",
        "rfid_present": True,
        "photo_type": "BOX",
        "signature": "DA",
        "findings": [
            {
                "component": "K",
                "raw_text": "K-3# Pit SG",
                "clauses": [
                    {"damage": "Pit", "location": "SG",
                     "iw_ow": "IW", "zones": ["A"], "condition": 3},
                ],
            },
        ],
        "warnings": [],
    })

    result, fake = _run(response)

    assert result.joint_number == "J-17"
    assert result.rfid_present is True
    assert result.photo_type == "BOX"
    assert len(result.findings) == 1
    assert result.findings[0].component == "K"
    # condition is the worst clause
    assert result.findings[0].condition == 3
    # the fake got called with the HMF prompt
    assert len(fake.calls) == 1
    _img_arg, prompt = fake.calls[0]
    assert isinstance(prompt, str) and prompt


# ```json fences get stripped

def test_code_fences_are_stripped():
    inner = json.dumps({"photo_type": "PIN", "findings": []})
    response = f"```json\n{inner}\n```"

    result, _ = _run(response)

    assert result.photo_type == "PIN"


# Text after the JSON is ignored

def test_trailing_prose_is_recovered():
    inner = json.dumps({"photo_type": "BOX", "findings": []})
    response = inner + "\n\nNote: the top-left of the photo was slightly blurry."

    result, _ = _run(response)

    assert result.photo_type == "BOX"


# An INSP-XX in the findings becomes the signature, not a finding

def test_inspector_signature_in_findings_is_recovered():
    response = json.dumps({
        "photo_type": "BOX",
        # no signature field, the model put it in findings
        "findings": [
            {"component": "INSP", "raw_text": "INSP-DA", "clauses": []},
            {"component": "K", "raw_text": "K-2#",
             "clauses": [{"condition": 2, "damage": ""}]},
        ],
        "warnings": [],
    })

    result, _ = _run(response)

    assert result.signature == "DA"
    assert all(f.component != "INSP" for f in result.findings)
    assert any("findings array" in w for w in result.warnings)


# Missing components for the photo type give a warning

def test_missing_expected_components_warns():
    # HMF BOX expects H1, H2, C, K, B, MT, LP; we only give K
    response = json.dumps({
        "photo_type": "BOX",
        "findings": [
            {"component": "K", "raw_text": "K-2#",
             "clauses": [{"condition": 2, "damage": ""}]},
        ],
        "warnings": [],
    })

    result, _ = _run(response)

    assert any("Missing expected components" in w for w in result.warnings)
