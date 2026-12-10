"""Visual settings for the rooms in Ember's record player."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RoomAtmosphere:
    title: tuple[str, str]
    description: tuple[str, str]
    image: str


DEFAULT_ROOM = 'walnut'

ROOMS = {
    DEFAULT_ROOM: RoomAtmosphere(
        ('Walnut Room', 'Ореховая гостиная'),
        ('A warm lamp, walnut grain and quiet shelves.',
         'Тёплый свет лампы, ореховое дерево и книжные полки.'),
        'record-deck-room-v2.jpg',
    ),
    'velvet': RoomAtmosphere(
        ('Velvet Lounge', 'Бархатный зал'),
        ('Burgundy velvet and soft brass light in a jazz lounge.',
         'Бордовый бархат и мягкий свет латунных ламп в джазовом зале.'),
        'record-deck-room-velvet.jpg',
    ),
    'blue-hour': RoomAtmosphere(
        ('Blue Hour', 'Синий час'),
        ('Rain on loft windows, a blue skyline and a warm light by the glass.',
         'Дождь на окнах лофта, синий город и тёплая лампа у стекла.'),
        'record-deck-room-blue-hour.jpg',
    ),
}


def room_asset(room_id: str) -> str:
    return ROOMS.get(room_id, ROOMS[DEFAULT_ROOM]).image
