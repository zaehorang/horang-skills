import unittest
from unittest import mock

from app import weather


class WeatherTest(unittest.TestCase):
    def test_today(self):
        with mock.patch("app.weather.get_json", return_value={"today": "sunny"}):
            self.assertEqual(weather.today("seoul"), "sunny")
