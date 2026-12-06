"""Documented token creation contract and token usability."""

import allure
import pytest

from checkers.create_token import check_created_token
from checkers.get_bookings import check_get_bookings_response
from checkers.update_booking import check_update_booking_json_response
from helpers.models import Booking
from tests.client import ApiClient

pytestmark = [allure.epic('CreateToken - positive'), pytest.mark.positive]


@allure.feature('Validate successful creation with configured credentials')
class TestCreateTokenContract:

    @allure.story('Return HTTP 200 and a string token for valid credentials')
    def test_create_token(self, api: ApiClient, credentials: dict[str, str]) -> None:
        response = api.create_token(payload=credentials)
        check_created_token(response)


@allure.feature('Verify that an issued token authorizes an operation on test-owned data')
class TestTokenUsage:

    @allure.story('Update a booking with the token and confirm the change through an independent read')
    def test_token_authorizes_update(self, api: ApiClient, credentials: dict[str, str], booking: Booking) -> None:
        response = api.create_token(payload=credentials)
        token = check_created_token(response)
        updated_payload = {**booking.payload, 'firstname': booking.payload['firstname'] + 'Updated'}
        response = api.update_booking(booking.booking_id, updated_payload, token)
        check_update_booking_json_response(response, updated_payload)
        params = {'firstname': updated_payload['firstname'], 'lastname': updated_payload['lastname']}
        response = api.get_bookings(params=params)
        check_get_bookings_response(response, exact_ids={booking.booking_id})


@allure.feature('Record current token uniqueness and validity after a second issuance')
@pytest.mark.current_behavior
class TestTokenReissuance:

    @allure.story('Issue a distinct second token and verify that both tokens still authorize updates')
    def test_current_behavior_after_token_reissuance(
        self, api: ApiClient, credentials: dict[str, str], token: str, booking: Booking
    ) -> None:
        # The expected uniqueness and revocation behavior is unspecified in the documentation.
        # This test records current behavior: tokens differ and both remain usable after reissuance.
        response = api.create_token(payload=credentials)
        second_token = check_created_token(response)
        tokens_differ = token != second_token
        assert tokens_differ, 'Repeated issuance returned the same token'

        for label, issued_token in [('Second', second_token), ('FirstAfterReissuance', token)]:
            updated_payload = {**booking.payload, 'firstname': booking.payload['firstname'] + label}
            response = api.update_booking(booking.booking_id, updated_payload, issued_token)
            check_update_booking_json_response(response, updated_payload)
            params = {'firstname': updated_payload['firstname'], 'lastname': updated_payload['lastname']}
            response = api.get_bookings(params=params)
            check_get_bookings_response(response, exact_ids={booking.booking_id})
