"""Documented Basic and Cookie deletion with independent absence checks."""

from collections.abc import Callable

import allure
import pytest

from checkers.common import check_booking
from checkers.delete_booking import check_delete_booking_response
from checkers.delete_booking import check_deleted_booking
from helpers.models import Booking
from tests.client import ApiClient

pytestmark = [allure.epic('DeleteBooking - positive'), pytest.mark.positive]


@allure.feature('Verify deletion of exactly the targeted booking with Basic authentication')
class TestDeleteBookingContract:

    @allure.story('Delete the target, confirm its absence and preserve a separate owned booking')
    def test_delete_booking(
        self, api: ApiClient, booking: Booking, create_booking: Callable[..., Booking], basic_auth: tuple[str, str]
    ) -> None:
        control_booking = create_booking()
        response = api.delete_booking(booking.booking_id, auth=basic_auth)
        check_delete_booking_response(response)
        check_deleted_booking(api, booking.booking_id)
        check_booking(api, control_booking.booking_id, control_booking.payload)


@allure.feature('Verify deletion using only a newly issued Cookie token')
class TestDeleteBookingAuthorization:

    @allure.story('Delete the owned record using a token without Basic authentication fallback')
    def test_token_authentication(self, api: ApiClient, booking: Booking, token: str) -> None:
        response = api.delete_booking(booking.booking_id, token=token)
        check_delete_booking_response(response)
        check_deleted_booking(api, booking.booking_id)
