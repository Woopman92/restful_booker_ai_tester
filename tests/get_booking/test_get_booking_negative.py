"""Observed retrieval failures where the documentation specifies no error responses."""

import allure
import pytest

from checkers.common import check_plain_text_error
from helpers.models import Booking
from tests.client import ApiClient

pytestmark = [allure.epic('GetBooking - negative'), pytest.mark.negative, pytest.mark.current_behavior]


@allure.feature('Record the response for a previously deleted test-owned booking')
class TestMissingBooking:

    @allure.story('Return the observed plain-text 404 without leaking another booking')
    def test_deleted_booking(self, api: ApiClient, deleted_booking: Booking) -> None:
        # The expected error result is unspecified; record current behavior: HTTP 404 with Not Found.
        response = api.get_booking(deleted_booking.booking_id, expected_status_code=404)
        check_plain_text_error(response)


@allure.feature('Record boundary and malformed path ID handling')
class TestInvalidBookingId:

    @allure.story('Record the response to an ID outside the tested valid ID class')
    @pytest.mark.parametrize(
        'booking_id', ['not-an-id', '0', '-1', '0.5'], ids=['non-numeric', 'zero', 'negative', 'fractional']
    )
    def test_invalid_id(self, api: ApiClient, booking: Booking, booking_id: str) -> None:
        # ID constraints and error responses are unspecified; record current behavior: HTTP 404.
        response = api.get_booking(booking_id, expected_status_code=404)
        check_plain_text_error(response)


@allure.feature('Record media negotiation errors without changing the shared session')
class TestUnsupportedAccept:

    @allure.story('Record the current response to an unsupported Accept media type')
    def test_unsupported_accept(self, api: ApiClient, booking: Booking) -> None:
        # The expected error result is unspecified; record current behavior: HTTP 418 with a plain-text error.
        response = api.get_booking(booking.booking_id, accept='application/pdf', expected_status_code=418)
        check_plain_text_error(response)
