# Turntables in the Ember showroom

The three transparent deck renders in `assets/record-deck-studio.png` with its separate lid layer,
`assets/record-deck-portable.png` with its separate clamp layer, and
`assets/record-deck-retro.png` with its separate fader handles are adaptations
of the following models.
The original models and their adaptations are credited under
[Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

| Ember deck | Source and author | Source archive SHA-256 |
| --- | --- | --- |
| Studio | [Vinyl record-player](https://sketchfab.com/3d-models/vinyl-record-player-bd082df3848d4cf39bfc9f60820e6d30) by [drewetkorobkin](https://sketchfab.com/drewetkorobkin) | `737b03088edf9edd686414aa122c7f2906e7b6cfd0cba106417f7cb447ce854e` |
| Portable | [Sound Burger](https://sketchfab.com/3d-models/sound-burger-ed40ed377d654d8e833ade0950f17162) by [vfrckkkf](https://sketchfab.com/vfrckkkf) | `be746fb5cab3bc364d09bd3419a4d575696bb67b4afbefa1184496bfe51fa09d` |
| Retro | [Record Player (Philips GF-623)](https://sketchfab.com/3d-models/record-player-philips-gf-623-d8c332152d8841e8b0122bc483682434) by [AleixoAlonso](https://sketchfab.com/AleixoAlonso) | `cedd21293f3250ff5b1cacb5321a3b97eb9547ba4a943458d46b76d70b84df82` |

Ember adapted framing and lighting, separated the Sound Burger clamp from
its base, and retained its original yellow enclosure. Sound Burger's
record and the original moving arm meshes are removed so the player can
animate the album artwork and stylus independently. Ember removed the studio deck's
lid and retained its original hinges, latch and handle. Ember draws the
record and working controls over the prepared deck layers.

Use `tools/render_showroom_decks.py` to regenerate the layers from the
original Sketchfab GLBs.
