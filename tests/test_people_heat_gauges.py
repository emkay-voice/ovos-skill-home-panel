"""Who is home, meters, the heat page and pages that can be turned off."""
import copy
import datetime

from conftest import HOME

from ovos_skill_home_panel import panel

NOW = datetime.datetime(2026, 12, 21, 10, 0)


def add_house(home):
    """Two more thermostats, the house's own temperature (in no room) and a car."""
    home["devices"] += [
        {"id": "demo:heat2", "name": "Radiator", "room": "home:bedroom", "kind": "climate",
         "capabilities": {"target_temperature": {"step": 0.5}, "temperature": {}},
         "state": {"target_temperature": 19.0, "temperature": 18.4}, "available": True},
        {"id": "demo:house", "name": "Temperatur i huset", "room": None, "kind": "sensor",
         "capabilities": {"temperature": {}, "humidity": {}}, "state": {"temperature": 21.3, "humidity": 44},
         "available": True},
        {"id": "demo:car", "name": "Renault 5", "room": None, "kind": "sensor",
         "capabilities": {"battery": {}, "charging": {}, "plugged": {}, "range": {}},
         "state": {"battery": 78, "charging": True, "plugged": True, "range": 214}, "available": True},
        {"id": "demo:remote", "name": "Fjernbetjening", "room": "home:kitchen", "kind": "sensor",
         "capabilities": {"battery": {}}, "state": {"battery": 12}, "available": True},
    ]
    return home


def now(home, words, settings=None, presence=None):
    return panel.now_page(home, words, settings or {}, {}, [], {}, NOW, 0.0, presence)


def test_meters_by_default_the_house_s_temperature_and_the_car(home, da):
    page = now(add_house(home), da)
    assert [(g["name"], g["text"], g["sub"]) for g in page["gauges"]] == [
        ("Renault 5", "78 %", "lader · 214 km"), ("Temperatur i huset", "21,3°", "")]
    car = page["gauges"][0]
    assert (car["value"], car["min"], car["max"]) == (78, 0, 100)


def test_a_remote_s_battery_is_no_meter(home, da):
    keys = {g["key"] for g in panel.gauge_options(add_house(home), da)}
    assert "demo:remote|battery" not in keys and "demo:car|battery" in keys
    assert "demo:house|humidity" in keys


def test_meters_chosen_on_the_control_panel(home, da):
    page = now(add_house(home), da, {"gauges": ["demo:house|humidity"]})
    assert [g["key"] for g in page["gauges"]] == ["demo:house|humidity"]
    assert now(add_house(home), da, {"gauges": [], "now_open": False, "now_people": False}) is None or \
        not now(add_house(home), da, {"gauges": [], "now_open": False})["gauges"]


def test_who_is_home_from_the_home_and_the_scanner(home, da):
    home["people"] = [{"id": "person:mor", "name": "Mor", "home": True}, {"id": "person:far", "name": "Far", "home": False}]
    scanner = [{"id": "aa", "name": "far", "state": "home"}, {"id": "bb", "name": "Sonia", "state": "away"}]
    who = panel.people(home, scanner, da)
    assert [(p["name"], p["home"], p["text"]) for p in who] == [
        ("Far", True, "Hjemme"), ("Mor", True, "Hjemme"), ("Sonia", False, "Ude")]


def test_one_person_is_no_news(home, da):
    home["people"] = [{"id": "person:mor", "name": "Mor", "home": True}]
    page = now(home, da)
    assert page is None or page["people"] == []
    home["people"].append({"id": "person:far", "name": "Far", "home": False})
    assert [p["name"] for p in now(home, da)["people"]] == ["Mor", "Far"]
    assert now(home, da, {"now_people": False}) is None or now(home, da, {"now_people": False})["people"] == []


def test_someone_coming_home_is_a_line_on_right_now(home, da):
    ev = {"type": "person.arrived", "device": None, "data": {"person": "person:mor", "name": "Mor"}}
    page = panel.now_page(home, da, {}, {}, [(0.0, NOW, ev)], {}, NOW, 10.0)
    assert {"value": "10:00", "name": "Mor: kom hjem"} in page["readings"]


def test_the_heat_page_with_two_thermostats(home, da):
    page = panel.heat_page(add_house(home), da)
    assert page["title"] == "Varme"
    assert [(g["text"], g["sub"]) for g in page["gauges"]] == [("18,4°", "Soveværelse · → 19°"), ("20,8°", "Stue · → 21,5°")]
    assert len(page["heat"]) == 4
    assert panel.heat_page(copy.deepcopy(HOME), da) is None   # one thermostat: its room's page is enough


def test_pages_turned_off(home, da):
    home = add_house(home)
    pages = panel.pages(home, "home:kitchen", da, now(home, da))
    assert [p["id"] for p in pages] == ["home:kitchen", "now", "scenes", "more"]
    assert "heat" in [p["id"] for p in pages[-1]["places"]]
    off = {"page_now": False, "page_scenes": False, "page_heat": False, "page_rooms": False, "page_all": False}
    assert [p["id"] for p in panel.pages(home, "home:kitchen", da, now(home, da), off)] == ["home:kitchen"]
    # nothing else on: still one page to show
    assert [p["id"] for p in panel.pages(home, None, da, None, off)] == ["pick"]


def add_more(home):
    """The weather, the price of a kWh, what the house uses, and two plants."""
    home["devices"] += [
        {"id": "demo:weather", "name": "Home", "room": None, "kind": "weather",
         "capabilities": {"condition": {}, "temperature": {}}, "state": {"condition": "rain", "temperature": 4.1}},
        {"id": "demo:price", "name": "Strømpris", "room": None, "kind": "sensor",
         "capabilities": {"price": {"currency": "kr"}}, "state": {"price": 2.98}},
        {"id": "demo:meter", "name": "Huset", "room": None, "kind": "sensor",
         "capabilities": {"power": {}}, "state": {"power": 1171}},
        {"id": "demo:monstera", "name": "Monstera", "room": "home:living-room", "kind": "plant",
         "capabilities": {"thirsty": {}, "soil_moisture": {}}, "state": {"thirsty": True, "soil_moisture": 8}},
        {"id": "demo:fern", "name": "Bregne", "room": "home:kitchen", "kind": "plant",
         "capabilities": {"thirsty": {}}, "state": {"thirsty": False}},
    ]
    return home


def test_meters_in_order_the_weather_the_car_the_price_and_the_house(home, da):
    page = now(add_more(add_house(home)), da)
    assert [(g["name"], g["text"], g["sub"]) for g in page["gauges"]] == [
        ("Ude", "4,1°", "regn"), ("Renault 5", "78 %", "lader · 214 km"), ("Strømpris", "2,98 kr", "pr. kWh"),
        ("Huset", "1171 W", "")]


def test_the_plants_thirsty_first(home, da):
    page = panel.plants_page(add_more(home), da)
    assert page["title"] == "Planter"
    assert [(g["name"], g["text"], g["sub"]) for g in page["gauges"]] == [("Monstera", "8 %", "Stue · trænger til vand")]
    assert page["readings"] == [{"value": "har det godt", "name": "Bregne · Køkken"}]
    assert panel.plants_page(copy.deepcopy(HOME), da) is None


def test_a_thirsty_plant_is_a_line_on_right_now(home, da):
    page = now(add_more(home), da)
    assert {"value": "trænger til vand", "name": "Monstera"} in page["readings"]
    assert {"value": "trænger til vand", "name": "Monstera"} not in (now(add_more(copy.deepcopy(HOME)), da, {"now_plants": False}) or {}).get("readings", [])


def test_the_plants_page_can_be_turned_off(home, da):
    home = add_more(home)
    places = lambda settings=None: [p["id"] for p in panel.pages(home, "home:kitchen", da, None, settings)[-1]["places"]]
    assert "plants" in places()
    assert "plants" not in places({"page_plants": False})


def test_the_house_s_meter_in_a_room_is_still_the_house_s(home, da):
    home["devices"].append({"id": "demo:ams", "name": "Strøm", "room": "home:kitchen", "kind": "sensor",
                            "capabilities": {"power": {}, "energy": {}}, "state": {"power": 371, "energy": 8.97}})
    home["devices"].append({"id": "demo:lamp-w", "name": "Bordlamper", "room": "home:kitchen", "kind": "sensor",
                            "capabilities": {"power": {}}, "state": {"power": 6.9}})
    keys = [g["key"] for g in now(home, da)["gauges"]]
    assert keys == ["demo:ams|power"]
    assert "demo:lamp-w|power" in {g["key"] for g in panel.gauge_options(home, da)}   # can be chosen
