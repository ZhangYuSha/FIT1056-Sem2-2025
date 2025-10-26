"""
Unit Tests for Observation Retrieval Helpers
============================================

This module contains unit tests for the helper functions related to
retrieving clinical observations. It tests the business logic for
fetching observations in isolation from the API endpoints.
"""

import pytest
from backend.main import get_observation_options
from backend.main import MoodOption, EatingOption

def test_get_observation_options_structure():
    saved = get_observation_options()

    assert isinstance(saved, dict)

    keys = ["mood", "eating_habits", "pain_scale"]
    for key in keys:
        assert key in saved

def test_get_observation_options_content():
    saved = get_observation_options()

    mood_list = [option.value for option in MoodOption]
    assert saved["mood"] == mood_list

    eating_habits = [option.value for option in EatingOption]
    assert saved["eating_habits"] == eating_habits

    assert saved["pain_scale"] == list(range(1, 11))

def test_get_observation_options_non_empty():
    saved = get_observation_options()

    assert len(saved["mood"]) > 0
    assert len(saved["eating_habits"]) > 0
    assert len(saved["pain_scale"]) == 10
