"""Observed handling of missing fields, invalid values and unsupported representations."""

import json
from typing import Any

import allure
import pytest

from checkers.common import check_plain_text_error
from checkers.create_booking import check_create_booking_json_response
from tests.client import ApiClient
from tests.create_booking.support import CreationTracker

pytestmark = [allure.epic('CreateBooking - negative'), pytest.mark.negative, pytest.mark.current_behavior]


@allure.feature('Record required-field omissions without assuming undocumented error codes')
class TestMissingBookingFields:

    @allure.story('Record the current server error when a validated mandatory field is absent')
    @pytest.mark.parametrize('field', ['firstname', 'lastname', 'totalprice', 'depositpaid', 'bookingdates'])
    def test_missing_field(self, api: ApiClient, booking_payload: dict[str, Any], field: str) -> None:
        # Error handling is unspecified; record the current HTTP 500 response.
        del booking_payload[field]
        response = api.create_booking(booking_payload, expected_status_code=500)
        check_plain_text_error(response)

    @allure.story('Record the current response when one mandatory booking date is absent')
    @pytest.mark.parametrize('field', ['checkin', 'checkout'])
    def test_missing_nested_date(self, api: ApiClient, booking_payload: dict[str, Any], field: str) -> None:
        # Error handling is unspecified; record the current HTTP 500 response.
        del booking_payload['bookingdates'][field]
        response = api.create_booking(booking_payload, expected_status_code=500)
        check_plain_text_error(response)

    @allure.story('Record acceptance of an omitted additionalneeds field despite its required annotation')
    def test_missing_additionalneeds(self, api: ApiClient, booking_payload: dict[str, Any]) -> None:
        # Invalid-input behavior is unspecified; the current service creates a record without this field.
        del booking_payload['additionalneeds']
        response = api.create_booking(booking_payload)
        check_create_booking_json_response(response, booking_payload, schema_example=booking_payload)


@allure.feature('Record type validation and coercion using separate tests for distinct outcomes')
class TestInvalidBookingTypes:

    @allure.story('Record rejection of non-string first or last names')
    @pytest.mark.parametrize('field', ['firstname', 'lastname'])
    @pytest.mark.parametrize('value', [None, 123, True, [], {}], ids=['null', 'number', 'boolean', 'array', 'object'])
    def test_invalid_name_type(self, api: ApiClient, booking_payload: dict[str, Any], field: str, value: Any) -> None:
        # Error handling is unspecified; record the current HTTP 500 response.
        booking_payload[field] = value
        response = api.create_booking(booking_payload, expected_status_code=500)
        check_plain_text_error(response)

    @allure.story('Record acceptance of additionalneeds values outside the documented string type')
    @pytest.mark.parametrize('value', [None, 123, True, [], {}], ids=['null', 'number', 'boolean', 'array', 'object'])
    def test_unvalidated_additionalneeds(self, api: ApiClient, booking_payload: dict[str, Any], value: Any) -> None:
        # Invalid-input behavior is unspecified; record the currently accepted value without coercion.
        booking_payload['additionalneeds'] = value
        response = api.create_booking(booking_payload)
        check_create_booking_json_response(response, booking_payload, schema_example=booking_payload)

    @allure.story('Record invalid price values represented as JSON null after creation')
    @pytest.mark.parametrize('value', ['bad', True, [], {}], ids=['string', 'boolean', 'array', 'object'])
    def test_price_coerced_to_null(self, api: ApiClient, booking_payload: dict[str, Any], value: Any) -> None:
        # Invalid-input behavior is unspecified; the current service returns a null price.
        booking_payload['totalprice'] = value
        expected = {**booking_payload, 'totalprice': None}
        response = api.create_booking(booking_payload)
        check_create_booking_json_response(response, expected, schema_example=expected)

    @allure.story('Record rejection of null in validated mandatory scalar fields')
    @pytest.mark.parametrize('field', ['totalprice', 'depositpaid'])
    def test_null_mandatory_field(self, api: ApiClient, booking_payload: dict[str, Any], field: str) -> None:
        # Error handling is unspecified; record the observed HTTP 500 for null price or deposit.
        booking_payload[field] = None
        response = api.create_booking(booking_payload, expected_status_code=500)
        check_plain_text_error(response)

    @allure.story('Record conversion of a numeric string to an integer price')
    def test_numeric_string_price(self, api: ApiClient, booking_payload: dict[str, Any]) -> None:
        # Invalid-input behavior is unspecified; record the current string-to-number conversion.
        booking_payload['totalprice'] = '123'
        expected = {**booking_payload, 'totalprice': 123}
        response = api.create_booking(booking_payload)
        check_create_booking_json_response(response, expected, schema_example=expected)

    @allure.story('Record coercion of non-boolean deposit values')
    @pytest.mark.parametrize(
        ('value', 'expected'),
        [('false', True), (0, False), ([], True), ({}, True)],
        ids=['string', 'number', 'array', 'object'],
    )
    def test_deposit_coercion(
        self, api: ApiClient, booking_payload: dict[str, Any], value: Any, expected: bool
    ) -> None:
        # Invalid-input behavior is unspecified; record the currently observed boolean conversion.
        booking_payload['depositpaid'] = value
        expected_payload = {**booking_payload, 'depositpaid': expected}
        response = api.create_booking(booking_payload)
        check_create_booking_json_response(response, expected_payload, schema_example=expected_payload)

    @allure.story('Record rejection of invalid bookingdates container types')
    @pytest.mark.parametrize('value', [None, [], 'invalid'], ids=['null', 'array', 'string'])
    def test_invalid_dates_object(self, api: ApiClient, booking_payload: dict[str, Any], value: Any) -> None:
        # Error handling is unspecified; record the current HTTP 500 response.
        booking_payload['bookingdates'] = value
        response = api.create_booking(booking_payload, expected_status_code=500)
        check_plain_text_error(response)


@allure.feature('Record date normalization and acceptance of undefined interval boundaries')
class TestInvalidBookingDates:

    @allure.story('Record normalization of invalid dates and the placeholder used for unparseable dates')
    @pytest.mark.parametrize('field', ['checkin', 'checkout'])
    @pytest.mark.parametrize(
        ('value', 'expected'),
        [('2030-02-30', '2030-03-02'), ('2030-02-29', '2030-03-01'), ('2030/06/15', '2030-06-15'),
         ('not-a-date', '0NaN-aN-aN'), ('2030-13-01', '0NaN-aN-aN'), ('2030-06-00', '0NaN-aN-aN')],
        ids=['impossible-day', 'non-leap-year', 'wrong-separator', 'not-a-date', 'invalid-month', 'zero-day'],
    )
    def test_invalid_date_values(
        self, api: ApiClient, booking_payload: dict[str, Any], field: str, value: str, expected: str
    ) -> None:
        # Invalid-input behavior is unspecified; record the current date normalization or placeholder.
        booking_payload['bookingdates'][field] = value
        expected_payload = {**booking_payload, 'bookingdates': {**booking_payload['bookingdates'], field: expected}}
        response = api.create_booking(booking_payload)
        check_create_booking_json_response(response, expected_payload, schema_example=expected_payload)

    @allure.story('Record acceptance of equal dates and intervals with checkout before checkin')
    @pytest.mark.parametrize(
        ('checkin', 'checkout'),
        [('2030-06-15', '2030-06-15'), ('2030-06-15', '2030-06-14')],
        ids=['equal-dates', 'reversed-interval'],
    )
    def test_undefined_interval(
        self, api: ApiClient, booking_payload: dict[str, Any], checkin: str, checkout: str
    ) -> None:
        # The allowed interval relation is unspecified; record current acceptance without changes.
        booking_payload['bookingdates'] = {'checkin': checkin, 'checkout': checkout}
        response = api.create_booking(booking_payload)
        check_create_booking_json_response(response, booking_payload, schema_example=booking_payload)


@allure.feature('Record parser failures, unknown fields and unsupported media types')
class TestInvalidBookingPayload:

    @allure.story('Record the current response to a completely empty JSON body')
    def test_empty_body(self, api: ApiClient) -> None:
        # Error handling is unspecified; record the current HTTP 500 response.
        response = api.create_booking(body='', expected_status_code=500)
        check_plain_text_error(response)

    @allure.story('Record the parser error for malformed JSON or XML')
    @pytest.mark.parametrize(
        ('body', 'content_type'),
        [('{"firstname":', 'application/json'), ('<booking>', 'text/xml')],
        ids=['malformed-json', 'malformed-xml'],
    )
    def test_malformed_body(self, api: ApiClient, body: str, content_type: str) -> None:
        # Error handling is unspecified; record the current HTTP 400 response.
        response = api.create_booking(body=body, content_type=content_type, expected_status_code=400)
        check_plain_text_error(response)

    @allure.story('Record handling of a JSON body without a supported JSON media type')
    @pytest.mark.parametrize('content_type', ['text/plain', None], ids=['unsupported', 'absent'])
    def test_unparsed_content_type(
        self, api: ApiClient, booking_payload: dict[str, Any], content_type: str | None
    ) -> None:
        # Error handling is unspecified; record the current HTTP 500 response.
        body = json.dumps(booking_payload)
        response = api.create_booking(body=body, content_type=content_type, expected_status_code=500)
        check_plain_text_error(response)

    @allure.story('Record an error response that still creates a record, recovered during cleanup')
    @pytest.mark.parametrize('accept', ['application/pdf', None], ids=['unsupported', 'absent'])
    def test_unusable_accept(
        self, api: ApiClient, booking_payload: dict[str, Any], creation_tracker: CreationTracker, accept: str | None
    ) -> None:
        # Error handling is unspecified; the current service returns 418 after persisting the booking.
        creation_tracker.expected_recovered_count = 1
        response = api.create_booking(booking_payload, accept=accept, expected_status_code=418)
        check_plain_text_error(response)

    @allure.story('Record that an unknown request field is omitted from the created booking')
    def test_unknown_field(self, api: ApiClient, booking_payload: dict[str, Any]) -> None:
        # Unknown-field handling is unspecified; record the current omission of that field.
        booking_payload['unknown'] = 'extra'
        expected = {key: value for key, value in booking_payload.items() if key != 'unknown'}
        response = api.create_booking(booking_payload)
        check_create_booking_json_response(response, expected, schema_example=expected)
