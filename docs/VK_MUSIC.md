# VK Music in Emberbox Audio

[Русский](VK_MUSIC.ru.md)

Experimental desktop source on the `develop/0.x` branch.

1. Choose **VK Music** in Ember’s source menu.
2. Select **Open VK Music**, sign in on the VK website, and play a track.
3. Ember detects the session when the browser publishes a VK URL through MPRIS. If your browser omits the URL, choose the browser playing VK Music under **Sources → Other players**.

Title, artist, artwork, pause, track changes and seeking depend on what the browser exposes. An explicitly bound session with no URL, volume and the audio visualizer can apply to the entire browser. For independent control, keep a single active audio tab there. Select the main **VK Music** card again to clear the manual binding.

Browsing, playlists, subscriptions, recommendations and sign-in stay on the VK website. Ember does not read cookies or passwords or use VK’s private API. The Ember queue, favourites sync and EmberFlow are unavailable for this source.
