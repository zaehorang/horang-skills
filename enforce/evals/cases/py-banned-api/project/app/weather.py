from app.http import get_json


def today(city):
    return get_json(f"https://weather.example.com/{city}")["today"]
