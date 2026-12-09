"""Regressions reproduced during the current evidence collection."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.grounding import Grounder
from neuropilot.agent.planner import ClarificationNeeded

def test_partial_visual_label_cannot_be_claimed_as_exact_requested_link():
    with pytest.raises(ClarificationNeeded,match='fully match'):
        Grounder._validate_visual_label({'text':'Methods reference','confidence':.99},'Nonexistent reference')

def test_visible_named_link_and_explicit_top_result_are_preserved():
    Grounder._validate_visual_label({'text':'Research overview'},'Research overview')
    Grounder._validate_visual_label({'text':'Methods reference'},'top result')
