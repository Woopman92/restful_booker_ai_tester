"""Full replacement, authentication, valid boundaries and response formats."""

from typing import Any

import allure
import pytest

from checkers.common import check_booking
from checkers.errors import FormResponseMismatch
from checkers.errors import ResponseValuesMismatch
from checkers.update_booking import check_update_booking_form_response
from checkers.update_booking import check_update_booking_json_response
from checkers.update_booking import check_update_booking_xml_response
from helpers.models import Booking
from helpers.payloads import form_payload
from helpers.payloads import xml_payload
from tests.client import ApiClient

pytestmark = [allure.epic('UpdateBooking - positive'), pytest.mark.positive]


@allure.feature('Verify complete replacement and repeated identical PUT operations')
class TestUpdateBookingContract:

    @allure.story('Replace every field with Basic authentication and preserve the original booking ID')
    def test_full_update(
        self, api: ApiClient, booking: Booking, replacement_payload: dict[str, Any], basic_auth: tuple[str, str]
    ) -> None:
        response = api.update_booking(booking.booking_id, replacement_payload, auth=basic_auth)
        check_update_booking_json_response(response, replacement_payload)
        check_booking(api, booking.booking_id, replacement_payload)

    @allure.story("Repeat the fixture's valid PUT and verify the same persisted replacement state")
    def test_repeated_update(self, api: ApiClient, updated_booking: Booking, basic_auth: tuple[str, str]) -> None:
        response = api.update_booking(updated_booking.booking_id, updated_booking.payload, auth=basic_auth)
        check_update_booking_json_response(response, updated_booking.payload)
        check_booking(api, updated_booking.booking_id, updated_booking.payload)


@allure.feature('Verify token authentication separately from the Basic-authenticated contract test')
class TestUpdateBookingAuthorization:

    @allure.story('Authorize a complete replacement using only a newly issued Cookie token')
    def test_token_authentication(
        self, api: ApiClient, booking: Booking, replacement_payload: dict[str, Any], token: str
    ) -> None:
        response = api.update_booking(booking.booking_id, replacement_payload, token=token)
        check_update_booking_json_response(response, replacement_payload)
        check_booking(api, booking.booking_id, replacement_payload)


@allure.feature('Check valid field types and boundaries without invented business constraints')
class TestUpdateBookingValues:

    @allure.story('Invert the initial deposit flag with one PUT and verify the persisted value')
    @pytest.mark.parametrize(
        'booking',
        [{'depositpaid': True}, {'depositpaid': False}],
        indirect=True,
        ids=['paid-to-unpaid', 'unpaid-to-paid'],
    )
    def test_deposit_transitions(
        self, api: ApiClient, booking: Booking, replacement_payload: dict[str, Any], basic_auth: tuple[str, str]
    ) -> None:
        response = api.update_booking(booking.booking_id, replacement_payload, auth=basic_auth)
        check_update_booking_json_response(response, replacement_payload)
        check_booking(api, booking.booking_id, replacement_payload)

    @allure.story('Persist integral JSON Numbers, including floating-point representations')
    @pytest.mark.parametrize('price', [-1, 0, 1, 123.0], ids=['negative', 'zero', 'positive', 'integral-float'])
    def test_integer_price(
        self,
        api: ApiClient,
        booking: Booking,
        replacement_payload: dict[str, Any],
        basic_auth: tuple[str, str],
        price: int | float
    ) -> None:
        replacement_payload['totalprice'] = price
        response = api.update_booking(booking.booking_id, replacement_payload, auth=basic_auth)
        check_update_booking_json_response(response, replacement_payload)
        check_booking(api, booking.booking_id, replacement_payload)

    @allure.story('Preserve the fractional part allowed by the documented Number type')
    def test_fractional_price(
        self,
        api: ApiClient,
        booking: Booking,
        replacement_payload: dict[str, Any],
        basic_auth: tuple[str, str],
        request: pytest.FixtureRequest
    ) -> None:
        replacement_payload['totalprice'] = 123.5
        response = api.update_booking(booking.booking_id, replacement_payload, auth=basic_auth)
        request.node.add_marker(
            pytest.mark.xfail(
                strict=True,
                raises=ResponseValuesMismatch,
                reason='UpdateBooking documents totalprice as Number without an integer restriction; '
                'PUT totalprice=123.5 currently returns 123, and subsequent GET also returns 123.',
            )
        )
        check_update_booking_json_response(response, replacement_payload)
        check_booking(api, booking.booking_id, replacement_payload)

    @allure.story('Persist empty and one-character strings without an undocumented minimum length')
    @pytest.mark.parametrize('field', ['firstname', 'lastname', 'additionalneeds'])
    @pytest.mark.parametrize('value', ['', 'x'], ids=['empty', 'one-character'])
    def test_short_strings(
        self,
        api: ApiClient,
        booking: Booking,
        replacement_payload: dict[str, Any],
        basic_auth: tuple[str, str],
        field: str,
        value: str
    ) -> None:
        replacement_payload[field] = value
        response = api.update_booking(booking.booking_id, replacement_payload, auth=basic_auth)
        check_update_booking_json_response(response, replacement_payload)
        check_booking(api, booking.booking_id, replacement_payload)

    @allure.story('Preserve Unicode, spaces, apostrophes, hyphens and markup characters')
    def test_special_strings(
        self, api: ApiClient, booking: Booking, replacement_payload: dict[str, Any], basic_auth: tuple[str, str]
    ) -> None:
        replacement_payload['firstname'] += " Élodie O'Neil-李"
        replacement_payload['additionalneeds'] = 'Завтрак & tea <without sugar>'
        response = api.update_booking(booking.booking_id, replacement_payload, auth=basic_auth)
        check_update_booking_json_response(response, replacement_payload)
        check_booking(api, booking.booking_id, replacement_payload)

    @allure.story('Record preservation of an exploratory 1024-character value in each string field')
    @pytest.mark.parametrize('field', ['firstname', 'lastname', 'additionalneeds'])
    @pytest.mark.parametrize('value', ['a' * 1024, 'Ж' * 1024], ids=['ascii-1024', 'unicode-1024'])
    @pytest.mark.current_behavior
    def test_current_long_string(
        self,
        api: ApiClient,
        booking: Booking,
        replacement_payload: dict[str, Any],
        basic_auth: tuple[str, str],
        value: str,
        field: str
    ) -> None:
        # Maximum lengths are unspecified; record current acceptance without truncation.
        replacement_payload[field] = value
        response = api.update_booking(booking.booking_id, replacement_payload, auth=basic_auth)
        check_update_booking_json_response(response, replacement_payload)
        check_booking(api, booking.booking_id, replacement_payload)

    @allure.story('Preserve valid leap-day and year-boundary intervals')
    @pytest.mark.parametrize(
        ('checkin', 'checkout'),
        [('2028-02-29', '2028-03-01'), ('2030-12-31', '2031-01-01')],
        ids=['leap-day', 'year-transition'],
    )
    def test_calendar_dates(
        self,
        api: ApiClient,
        booking: Booking,
        replacement_payload: dict[str, Any],
        basic_auth: tuple[str, str],
        checkin: str,
        checkout: str
    ) -> None:
        replacement_payload['bookingdates'] = {'checkin': checkin, 'checkout': checkout}
        response = api.update_booking(booking.booking_id, replacement_payload, auth=basic_auth)
        check_update_booking_json_response(response, replacement_payload)
        check_booking(api, booking.booking_id, replacement_payload)


@allure.feature('Check the documented XML and form request and response formats')
class TestUpdateBookingFormats:

    @allure.story('Preserve either deposit flag supplied in a valid XML replacement')
    @pytest.mark.parametrize(
        'booking',
        [
            pytest.param({'depositpaid': True},
                         marks=pytest.mark.xfail(
                             strict=True,
                             raises=ResponseValuesMismatch,
                             reason=(
                                 'UpdateBooking documents Boolean depositpaid and XML input; '
                                 'XML depositpaid=false currently becomes true.'
                             ),
                         )),
            pytest.param({'depositpaid': False}),
        ],
        indirect=True,
        ids=['paid-to-unpaid', 'unpaid-to-paid'],
    )
    def test_xml_input(
        self, api: ApiClient, booking: Booking, replacement_payload: dict[str, Any], basic_auth: tuple[str, str]
    ) -> None:
        body = xml_payload(replacement_payload)
        response = api.update_booking(booking.booking_id, body=body, content_type='text/xml', auth=basic_auth)
        check_update_booking_json_response(response, replacement_payload)
        check_booking(api, booking.booking_id, replacement_payload)

    @allure.story('Return an XML booking after a JSON replacement and persist all replacement fields')
    def test_xml_output(
        self, api: ApiClient, booking: Booking, replacement_payload: dict[str, Any], basic_auth: tuple[str, str]
    ) -> None:
        response = api.update_booking(
            booking.booking_id, replacement_payload, auth=basic_auth, accept='application/xml'
        )
        check_update_booking_xml_response(response, replacement_payload)
        check_booking(api, booking.booking_id, replacement_payload)

    @allure.story('Preserve either deposit flag supplied in a form replacement')
    @pytest.mark.parametrize(
        'booking',
        [
            pytest.param({'depositpaid': True},
                         marks=pytest.mark.xfail(
                             strict=True,
                             raises=ResponseValuesMismatch,
                             reason=(
                                 'UpdateBooking documents Boolean depositpaid and form input; '
                                 'form depositpaid=false currently becomes true.'
                             ),
                         )),
            pytest.param({'depositpaid': False}),
        ],
        indirect=True,
        ids=['paid-to-unpaid', 'unpaid-to-paid'],
    )
    def test_form_input(
        self, api: ApiClient, booking: Booking, replacement_payload: dict[str, Any], basic_auth: tuple[str, str]
    ) -> None:
        body = form_payload(replacement_payload)
        response = api.update_booking(
            booking.booking_id,
            body=body,
            content_type='application/x-www-form-urlencoded',
            auth=basic_auth,
        )
        check_update_booking_json_response(response, replacement_payload)
        check_booking(api, booking.booking_id, replacement_payload)

    @allure.story('Return the documented URL-encoded response after persisting the replacement')
    def test_form_output(
        self,
        api: ApiClient,
        booking: Booking,
        replacement_payload: dict[str, Any],
        basic_auth: tuple[str, str],
        request: pytest.FixtureRequest
    ) -> None:
        response = api.update_booking(
            booking.booking_id,
            replacement_payload,
            auth=basic_auth,
            accept='application/x-www-form-urlencoded',
        )
        check_booking(api, booking.booking_id, replacement_payload)
        request.node.add_marker(
            pytest.mark.xfail(
                strict=True,
                raises=FormResponseMismatch,
                reason='UpdateBooking documents a URL-encoded response example; the current body is '
                '"formurlencoded is not a function" with HTTP 200 text/html, although the update is persisted.',
            )
        )
        check_update_booking_form_response(response, replacement_payload)
