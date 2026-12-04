"""Documented success contract, optional filters and date boundaries."""

from collections.abc import Callable
from datetime import date
from datetime import timedelta

import allure
import pytest

from checkers.errors import ResponseValuesMismatch
from checkers.get_bookings import check_get_bookings_response
from helpers.models import Booking
from tests.client import ApiClient

pytestmark = [allure.epic('GetBookings - positive'), pytest.mark.positive]


@allure.feature('Validate the list response without assumptions about public database contents')
class TestGetBookingsContract:

    @allure.story('Return a unique ID array containing the booking created by this test')
    def test_list_contains_created_booking(self, api: ApiClient, booking: Booking) -> None:
        response = api.get_bookings()
        check_get_bookings_response(response, present_ids={booking.booking_id})


@allure.feature('Verify individual filters, their intersection, and exact name matching')
class TestGetBookingsNameFilters:

    @allure.story('Return exactly the owned booking for its unique name filters')
    @pytest.mark.parametrize('fields', [('firstname', ), ('lastname', ), ('firstname', 'lastname')])
    def test_filter_names(self, api: ApiClient, booking: Booking, fields: tuple[str, ...]) -> None:
        params = {field: booking.payload[field] for field in fields}
        response = api.get_bookings(params=params)
        check_get_bookings_response(response, exact_ids={booking.booking_id})

    @allure.story('Exclude bookings matching only one of two name filters')
    def test_filters_are_combined(self, api: ApiClient, create_booking: Callable[..., Booking]) -> None:
        target = create_booking()
        create_booking(firstname=target.payload['firstname'])
        create_booking(lastname=target.payload['lastname'])
        params = {field: target.payload[field] for field in ('firstname', 'lastname')}
        response = api.get_bookings(params=params)
        check_get_bookings_response(response, exact_ids={target.booking_id})

    @allure.story('Return an empty array for a valid name with no matching booking')
    @pytest.mark.parametrize('field', ['firstname', 'lastname'])
    def test_no_matching_name(self, api: ApiClient, booking: Booking, field: str) -> None:
        params = {field: booking.payload[field] + 'Absent'}
        response = api.get_bookings(params=params)
        check_get_bookings_response(response, exact_ids=set())

    @allure.story('Exclude the owned booking when only a prefix of its name is provided')
    def test_names_are_not_prefix_search(self, api: ApiClient, booking: Booking) -> None:
        params = {'firstname': booking.payload['firstname'][:-1], 'lastname': booking.payload['lastname']}
        response = api.get_bookings(params=params)
        check_get_bookings_response(response, exact_ids=set())


@allure.feature('Check the documented inclusive lower bound for both date filters')
class TestGetBookingsDateFilters:

    @allure.story('Check date boundaries where the service follows the documented contract')
    @pytest.mark.parametrize(
        ('field', 'offset', 'id_expectation'),
        [('checkin', -1, 'present_ids'), ('checkout', 0, 'present_ids'), ('checkin', 1, 'absent_ids')],
        ids=['checkin-day-before', 'checkout-equal', 'checkin-day-after'],
    )
    def test_date_boundary(
        self, api: ApiClient, booking: Booking, field: str, offset: int, id_expectation: str
    ) -> None:
        boundary = date.fromisoformat(booking.payload['bookingdates'][field]) + timedelta(days=offset)
        response = api.get_bookings(params={field: boundary.isoformat()})
        check_get_bookings_response(response, **{id_expectation: {booking.booking_id}})

    @allure.story('Check documented boundaries with confirmed filtering discrepancies')
    @pytest.mark.parametrize(
        ('field', 'offset', 'id_expectation'),
        [('checkin', 0, 'present_ids'), ('checkout', -1, 'present_ids'), ('checkout', 1, 'absent_ids')],
        ids=['checkin-equal', 'checkout-day-before', 'checkout-day-after'],
    )
    def test_date_boundary_contract_mismatch(
        self,
        api: ApiClient,
        booking: Booking,
        field: str,
        offset: int,
        id_expectation: str,
        request: pytest.FixtureRequest
    ) -> None:
        boundary = date.fromisoformat(booking.payload['bookingdates'][field]) + timedelta(days=offset)
        response = api.get_bookings(params={field: boundary.isoformat()})
        request.node.add_marker(
            pytest.mark.xfail(
                strict=True,
                raises=ResponseValuesMismatch,
                reason=f'GetBookings documents {field} >= filter date. '
                'Observed: checkin excludes equality; checkout excludes a booking after the filter '
                'and includes a booking before it. Confirmed against the public API.',
            )
        )
        check_get_bookings_response(response, **{id_expectation: {booking.booking_id}})

    @allure.story('Apply both name filters and both documented date lower bounds together')
    def test_all_filters_together(self, api: ApiClient, booking: Booking, request: pytest.FixtureRequest) -> None:
        params = {
            'firstname': booking.payload['firstname'],
            'lastname': booking.payload['lastname'],
            'checkin': '2030-06-14',
            'checkout': '2030-06-19',
        }
        response = api.get_bookings(params=params)
        request.node.add_marker(
            pytest.mark.xfail(
                strict=True,
                raises=ResponseValuesMismatch,
                reason='GetBookings documents checkout >= filter date; all four matching filters return [] '
                'for a booking with checkout 2030-06-20 and checkout filter 2030-06-19.',
            )
        )
        check_get_bookings_response(response, exact_ids={booking.booking_id})
