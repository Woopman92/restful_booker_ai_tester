"""Observed invalid PATCH inputs, authentication failures and persistence side effects."""

import json
from copy import deepcopy
from typing import Any

import allure
import pytest

from checkers.common import check_booking
from checkers.common import check_booking_json_response
from checkers.common import check_plain_text_error
from checkers.get_bookings import check_get_bookings_response
from checkers.partial_update_booking import check_serialization_error
from checkers.partial_update_booking import check_unreadable_booking
from helpers.models import Booking
from helpers.payloads import merge_booking_patch
from tests.client import ApiClient

pytestmark = [allure.epic('PartialUpdateBooking - negative'), pytest.mark.negative, pytest.mark.current_behavior]


@allure.feature('Check authentication failures without relying on tokens in the shared session')
class TestPartialUpdateBookingInvalidAuth:

    @allure.story('Record rejection of a partial update without authentication')
    def test_missing_auth(self, api: ApiClient, booking: Booking) -> None:
        # Expected error handling is unspecified; record current HTTP 403 with unchanged data.
        payload = {'firstname': booking.payload['firstname'] + 'Changed'}
        response = api.partial_update_booking(booking.booking_id, payload, expected_status_code=403)
        check_plain_text_error(response)
        check_booking(api, booking.booking_id, booking.payload)

    @allure.story('Record rejection of empty and unknown Cookie tokens')
    @pytest.mark.parametrize('token', ['', 'invalid'], ids=['empty-token', 'unknown-token'])
    def test_invalid_token(self, api: ApiClient, booking: Booking, token: str) -> None:
        # Expected error handling is unspecified; record current HTTP 403 with unchanged data.
        payload = {'firstname': booking.payload['firstname'] + 'Changed'}
        response = api.partial_update_booking(booking.booking_id, payload, token=token, expected_status_code=403)
        check_plain_text_error(response)
        check_booking(api, booking.booking_id, booking.payload)

    @allure.story('Record rejection when either Basic credential is wrong')
    @pytest.mark.parametrize('field', ['username', 'password'])
    def test_invalid_basic_credentials(
        self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str], field: str
    ) -> None:
        # Expected error handling is unspecified; record current HTTP 403 with unchanged data.
        credentials = dict(zip(('username', 'password'), basic_auth))
        credentials[field] += 'Invalid'
        auth = credentials['username'], credentials['password']
        payload = {'firstname': booking.payload['firstname'] + 'Changed'}
        response = api.partial_update_booking(booking.booking_id, payload, auth=auth, expected_status_code=403)
        check_plain_text_error(response)
        check_booking(api, booking.booking_id, booking.payload)

    @allure.story('Record rejection of unsupported and malformed Authorization headers')
    @pytest.mark.parametrize('authorization', ['Bearer invalid', 'Basic !!!'], ids=['wrong-scheme', 'malformed-basic'])
    def test_malformed_authorization(self, api: ApiClient, booking: Booking, authorization: str) -> None:
        # Expected error handling is unspecified; record current HTTP 403 with unchanged data.
        payload = {'firstname': booking.payload['firstname'] + 'Changed'}
        response = api.partial_update_booking(
            booking.booking_id, payload, authorization=authorization, expected_status_code=403
        )
        check_plain_text_error(response)
        check_booking(api, booking.booking_id, booking.payload)


@allure.feature('Record accepted invalid scalar types and their persisted representations')
class TestPartialUpdateBookingInvalidTypes:

    @allure.story('Record storage of non-string names and additional needs without coercion')
    @pytest.mark.parametrize('field', ['firstname', 'lastname', 'additionalneeds'])
    @pytest.mark.parametrize('value', [None, 123, True, [], {}], ids=['null', 'number', 'boolean', 'array', 'object'])
    def test_non_string_field(
        self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str], field: str, value: Any
    ) -> None:
        # Expected invalid-input handling is unspecified; record current acceptance and persistence.
        payload = {field: value}
        expected = merge_booking_patch(booking.payload, payload)
        response = api.partial_update_booking(booking.booking_id, payload, auth=basic_auth)
        check_booking_json_response(response, expected, schema_example=expected)
        check_booking(api, booking.booking_id, expected, schema_example=expected)

    @allure.story('Record the null price produced by invalid supplied price types')
    @pytest.mark.parametrize('value', [None, 'bad', True, [], {}], ids=['null', 'string', 'boolean', 'array', 'object'])
    def test_price_coerced_to_null(
        self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str], value: Any
    ) -> None:
        # Expected invalid-input handling is unspecified; record the current null price in PATCH and GET.
        payload = {'totalprice': value}
        expected = merge_booking_patch(booking.payload, {'totalprice': None})
        response = api.partial_update_booking(booking.booking_id, payload, auth=basic_auth)
        check_booking_json_response(response, expected, schema_example=expected)
        check_booking(api, booking.booking_id, expected, schema_example=expected)

    @allure.story('Record conversion of a numeric string to an integer')
    def test_numeric_string_price(self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str]) -> None:
        # Expected invalid-input handling is unspecified; record the current numeric conversion.
        payload = {'totalprice': '124'}
        expected = merge_booking_patch(booking.payload, {'totalprice': 124})
        response = api.partial_update_booking(booking.booking_id, payload, auth=basic_auth)
        check_booking_json_response(response, expected, schema_example=expected)
        check_booking(api, booking.booking_id, expected, schema_example=expected)

    @allure.story('Record Boolean conversion of non-Boolean deposit values')
    @pytest.mark.parametrize(
        ('booking', 'value', 'expected_value'),
        [
            ({'depositpaid': True}, None, False),
            ({'depositpaid': True}, 0, False),
            ({'depositpaid': False}, 1, True),
            ({'depositpaid': False}, 'false', True),
            ({'depositpaid': False}, [], True),
            ({'depositpaid': False}, {}, True),
        ],
        indirect=['booking'],
        ids=['null', 'zero', 'one', 'string', 'array', 'object'],
    )
    def test_deposit_coercion(
        self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str], value: Any, expected_value: bool
    ) -> None:
        # Expected invalid-input handling is unspecified; record the currently observed conversions.
        payload = {'depositpaid': value}
        expected = merge_booking_patch(booking.payload, {'depositpaid': expected_value})
        response = api.partial_update_booking(booking.booking_id, payload, auth=basic_auth)
        check_booking_json_response(response, expected, schema_example=expected)
        check_booking(api, booking.booking_id, expected, schema_example=expected)

    @allure.story('Record invalid-date placeholders after replacing bookingdates without valid dates')
    @pytest.mark.parametrize('value', [{}, [], 'invalid'], ids=['empty-object', 'array', 'string'])
    def test_invalid_dates_object(
        self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str], value: Any
    ) -> None:
        # Expected invalid-input handling is unspecified; record current persistence of both placeholders.
        payload = {'bookingdates': value}
        expected = merge_booking_patch(
            booking.payload, {'bookingdates': {'checkin': '0NaN-aN-aN', 'checkout': '0NaN-aN-aN'}}
        )
        response = api.partial_update_booking(booking.booking_id, payload, auth=basic_auth)
        check_booking_json_response(response, expected, schema_example=expected)
        check_booking(api, booking.booking_id, expected, schema_example=expected)

    @allure.story('Record a persisted null date object that breaks both PATCH and GET serialization')
    def test_null_dates_object(self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str]) -> None:
        # Expected invalid-input handling is unspecified; record current HTTP 200 with an error message.
        payload = {'bookingdates': None}
        message = "Cannot read properties of null (reading 'checkin')"
        response = api.partial_update_booking(booking.booking_id, payload, auth=basic_auth)
        check_serialization_error(response, message)
        check_unreadable_booking(api, booking.booking_id, message)


@allure.feature('Explore invalid calendar inputs while supplying the other date explicitly')
class TestPartialUpdateBookingInvalidDates:

    @allure.story('Record normalization and invalid-date placeholders for one supplied date')
    @pytest.mark.parametrize('field', ['checkin', 'checkout'])
    @pytest.mark.parametrize(('value', 'normalized'),
                             [
                                 ('2030-02-30', '2030-03-02'),
                                 ('2030-02-29', '2030-03-01'),
                                 ('2030/06/15', '2030-06-15'),
                                 ('not-a-date', '0NaN-aN-aN'),
                                 ('2030-13-01', '0NaN-aN-aN'),
                                 ('2030-00-15', '0NaN-aN-aN'),
                                 ('2030-06-00', '0NaN-aN-aN'),
                                 (None, '1970-01-01'),
                             ],
                             ids=[
                                 'impossible-day',
                                 'non-leap-year',
                                 'wrong-separator',
                                 'not-a-date',
                                 'invalid-month',
                                 'zero-month',
                                 'zero-day',
                                 'null'
                             ])
    def test_invalid_date_values(
        self,
        api: ApiClient,
        booking: Booking,
        basic_auth: tuple[str, str],
        field: str,
        value: str | None,
        normalized: str
    ) -> None:
        # Expected invalid-input handling is unspecified; record current serialized and persisted dates.
        dates = {**booking.payload['bookingdates'], field: value}
        payload = {'bookingdates': dates}
        expected = merge_booking_patch(booking.payload, {'bookingdates': {**dates, field: normalized}})
        response = api.partial_update_booking(booking.booking_id, payload, auth=basic_auth)
        check_booking_json_response(response, expected, schema_example=expected)
        check_booking(api, booking.booking_id, expected, schema_example=expected)

    @allure.story('Record acceptance of equal dates and a checkout preceding checkin')
    @pytest.mark.parametrize(('checkin', 'checkout'), [('2031-07-01', '2031-07-01'), ('2031-07-01', '2031-06-30')],
                             ids=['equal-dates', 'reversed-interval'])
    def test_undefined_interval(
        self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str], checkin: str, checkout: str
    ) -> None:
        # Expected interval constraints are unspecified; record current acceptance and persistence.
        payload = {'bookingdates': {'checkin': checkin, 'checkout': checkout}}
        expected = merge_booking_patch(booking.payload, payload)
        response = api.partial_update_booking(booking.booking_id, payload, auth=basic_auth)
        check_booking_json_response(response, expected, schema_example=expected)
        check_booking(api, booking.booking_id, expected, schema_example=expected)


@allure.feature('Record empty, unknown or malformed bodies and content negotiation side effects')
class TestPartialUpdateBookingInvalidPayload:

    @allure.story('Record a successful no-op when no recognized fields are supplied')
    @pytest.mark.parametrize('payload', [{}, {'unknown': 'extra'}], ids=['empty-object', 'unknown-only'])
    def test_no_known_fields(
        self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str], payload: dict[str, Any]
    ) -> None:
        # Expected handling is unspecified; record current HTTP 200 with the original data preserved.
        response = api.partial_update_booking(booking.booking_id, payload, auth=basic_auth)
        check_booking_json_response(response, booking.payload, schema_example=booking.payload)
        check_booking(api, booking.booking_id, booking.payload)

    @allure.story('Record omission of an unknown field while a recognized field changes')
    def test_unknown_field_with_valid_change(
        self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str]
    ) -> None:
        # Expected unknown-field handling is unspecified; record the current omission of the extra field.
        payload = {'firstname': booking.payload['firstname'] + 'Changed', 'unknown': 'extra'}
        expected = merge_booking_patch(booking.payload, {'firstname': payload['firstname']})
        response = api.partial_update_booking(booking.booking_id, payload, auth=basic_auth)
        check_booking_json_response(response, expected, schema_example=expected)
        check_booking(api, booking.booking_id, expected)

    @allure.story('Record an unchanged booking after an empty body or root JSON array')
    @pytest.mark.parametrize('body', ['', '[]'], ids=['empty-body', 'root-array'])
    def test_unstructured_noop(self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str], body: str) -> None:
        # Expected invalid-input handling is unspecified; record current HTTP 200 with unchanged data.
        response = api.partial_update_booking(booking.booking_id, body=body, auth=basic_auth)
        check_booking_json_response(response, booking.payload, schema_example=booking.payload)
        check_booking(api, booking.booking_id, booking.payload)

    @allure.story('Record parser rejection before the original booking changes')
    @pytest.mark.parametrize(('body', 'content_type'),
                             [('null', 'application/json'), ('{"firstname":', 'application/json'),
                              ('<booking>', 'text/xml')],
                             ids=['root-null', 'malformed-json', 'malformed-xml'])
    def test_malformed_body(
        self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str], body: str, content_type: str
    ) -> None:
        # Expected error handling is unspecified; record current HTTP 400 with unchanged data.
        response = api.partial_update_booking(
            booking.booking_id, body=body, content_type=content_type, auth=basic_auth, expected_status_code=400
        )
        check_plain_text_error(response)
        check_booking(api, booking.booking_id, booking.payload)

    @allure.story('Record a successful no-op for unparsed JSON text')
    @pytest.mark.parametrize('content_type', ['text/plain', None], ids=['unsupported', 'absent'])
    def test_unparsed_content_type(
        self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str], content_type: str | None
    ) -> None:
        # Expected header handling is unspecified; record current HTTP 200 with the original data preserved.
        body = json.dumps({'firstname': booking.payload['firstname'] + 'Changed'})
        response = api.partial_update_booking(booking.booking_id, body=body, content_type=content_type, auth=basic_auth)
        check_booking_json_response(response, booking.payload, schema_example=booking.payload)
        check_booking(api, booking.booking_id, booking.payload)

    @allure.story('Record a server error returned after the partial update has already been saved')
    @pytest.mark.parametrize('accept', ['application/pdf', None], ids=['unsupported', 'absent'])
    def test_unusable_accept(
        self, api: ApiClient, booking: Booking, basic_auth: tuple[str, str], accept: str | None
    ) -> None:
        # Expected header handling is unspecified; record current HTTP 500 despite the persisted change.
        payload = {'firstname': booking.payload['firstname'] + 'Changed'}
        expected = merge_booking_patch(booking.payload, payload)
        response = api.partial_update_booking(
            booking.booking_id, payload, auth=basic_auth, accept=accept, expected_status_code=500
        )
        check_plain_text_error(response)
        check_booking(api, booking.booking_id, expected)


@allure.feature('Target a previously deleted test-owned ID rather than a random public booking')
class TestPartialUpdateBookingMissingId:

    @allure.story('Record a missing-ID response and verify no matching booking was created')
    def test_deleted_id(self, api: ApiClient, deleted_booking: Booking, basic_auth: tuple[str, str]) -> None:
        # Expected missing-ID handling is unspecified; record HTTP 405 without resurrecting the owned record.
        payload = deepcopy(deleted_booking.payload)
        payload['firstname'] += 'Changed'
        response = api.partial_update_booking(
            deleted_booking.booking_id, payload, auth=basic_auth, expected_status_code=405
        )
        check_plain_text_error(response)
        response = api.get_bookings(params={'lastname': payload['lastname']})
        check_get_bookings_response(response, exact_ids=set())
