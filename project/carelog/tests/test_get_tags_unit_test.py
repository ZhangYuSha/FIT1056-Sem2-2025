import pytest
from backend.main import get_tags

def test_get_tags_structure():
    saved = get_tags()
    
    assert isinstance(saved, dict)
    
    assert "tags" in saved
    
    assert isinstance(saved["tags"], list)

def test_get_tags_content():
    saved = get_tags()
    required_tags = [
        "dietary restriction",
        "religious preference",
        "cultural need",
        "emotional support",
        "family-related",
        "NA"
    ]
    
    assert saved["tags"] == required_tags

def test_get_tags_non_empty():
    saved = get_tags()
    
    assert len(saved["tags"]) > 0
