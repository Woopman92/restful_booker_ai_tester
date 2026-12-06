"""Deletion response and resulting booking state checks."""

import allure
from requests import Response

from checkers.common import check_plain_text_error
from tests.client import ApiClient


@allure.step('Check the observed plain-text representation')
def check_delete_booking_response(response: Response) -> None:
    """
    Args:
        response: Successful DELETE response.

    Raises:
        AssertionError: Media type or response body differs.
    """
    # The response body and media type are unspecified; record their current representation.
    assert response.headers.get('Content-Type', '').split(';')[0] == 'text/plain'
    assert response.text == 'Created'


@allure.step('Read the owned ID and verify that the record is absent')
def check_deleted_booking(api: ApiClient, booking_id: int) -> None:
    """
    Args:
        api: Client used for the independent read.
        booking_id: ID of the test-owned deleted booking.

    Raises:
        AssertionError: Retrieval does not return the observed plain-text 404.
        requests.RequestException: Retrieval fails.
    """
    response = api.get_booking(booking_id, expected_status_code=404)
    check_plain_text_error(response)
