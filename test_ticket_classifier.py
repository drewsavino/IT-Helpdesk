"""Tests for ticket_classifier.py."""

import pytest
from it_helpdesk.ticket_classifier import classify, ClassificationResult


def test_network_classification():
    result = classify("My Wi-Fi keeps disconnecting")
    assert result.category == "Network"
    assert result.priority == "High"
    assert len(result.matched_keywords) > 0


def test_account_classification():
    result = classify("I forgot my password and can't log in")
    assert result.category == "Account"
    assert result.priority == "High"


def test_hardware_classification():
    result = classify("My monitor screen has gone black")
    assert result.category == "Hardware"


def test_software_classification():
    result = classify("Outlook keeps crashing when I open attachments")
    assert result.category == "Software"


def test_access_classification():
    result = classify("Access denied when I try to open the shared folder")
    assert result.category == "Access / Permissions"


def test_other_classification():
    result = classify("Something weird is happening")
    assert result.category == "Other"
    assert result.priority == "Low"


def test_empty_description_raises():
    with pytest.raises(ValueError):
        classify("")


def test_whitespace_only_raises():
    with pytest.raises(ValueError):
        classify("   ")


def test_result_has_suggestion():
    result = classify("VPN not working")
    assert len(result.suggestion) > 10


def test_most_keywords_wins():
    # "password reset login" has more Account keywords than anything else
    result = classify("I need a password reset, I cannot login to my account")
    assert result.category == "Account"
